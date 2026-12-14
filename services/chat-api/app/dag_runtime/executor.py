"""Server-side executor for administrator-authored DAG workflows.

Execution is deterministic and sequential in topological order. A condition
node activates only one outgoing port; a node with several incoming edges runs
once when the first active predecessor reaches it (an OR-merge), which keeps the
V1 contract small and easy to audit.
"""

from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.enterprise_capabilities.runtime import (
    CapabilityExecutionContext,
    InternalCapabilityService,
)
from app.infrastructure.request_context import reset_request_context, set_request_context
from app.llm.configured_models import (
    build_llm_client_from_config,
    get_default_model_config,
    get_model_config,
)
from app.llm.types import Message, Role
from app.product.execution_access import execution_is_allowed

from .graph import CONDITION_OPERATORS, PASSTHROUGH_NODE_TYPES
from .repository import DagWorkflowRepository

_TEMPLATE = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_.-]*)\s*\}\}")


class DagWorkflowExecutionError(RuntimeError):
    def __init__(self, message: str, *, node_id: str = "") -> None:
        super().__init__(message)
        self.node_id = node_id


class DagWorkflowCancelled(Exception):
    """Raised when the owning turn cancels the run between nodes."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _is_cancelled(context: CapabilityExecutionContext) -> bool:
    event = context.cancel_event
    return bool(event is not None and getattr(event, "is_set", lambda: False)())


def _topological_order(graph: dict[str, Any]) -> list[dict[str, Any]]:
    nodes = graph["nodes"]
    index = {node["id"]: position for position, node in enumerate(nodes)}
    indegree = {node["id"]: 0 for node in nodes}
    outgoing: dict[str, list[str]] = {node["id"]: [] for node in nodes}
    for edge in graph["edges"]:
        indegree[edge["target"]] += 1
        outgoing[edge["source"]].append(edge["target"])
    ready = sorted(
        (node_id for node_id, degree in indegree.items() if degree == 0),
        key=lambda node_id: index[node_id],
    )
    ordered: list[dict[str, Any]] = []
    while ready:
        node_id = ready.pop(0)
        ordered.append(next(node for node in nodes if node["id"] == node_id))
        for target in outgoing.get(node_id, []):
            indegree[target] -= 1
            if indegree[target] == 0:
                ready.append(target)
                ready.sort(key=lambda item: index[item])
    if len(ordered) != len(nodes):
        raise DagWorkflowExecutionError("workflow graph contains a cycle")
    return ordered


def _coerce_input(value: Any, value_type: str, name: str) -> Any:
    if value_type == "string":
        return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    if value_type == "boolean":
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in {"true", "1", "yes"}
        return bool(value)
    if value_type == "integer":
        try:
            return int(value)
        except (TypeError, ValueError) as exc:
            raise DagWorkflowExecutionError(f"input {name} must be an integer") from exc
    if value_type == "number":
        try:
            return float(value)
        except (TypeError, ValueError) as exc:
            raise DagWorkflowExecutionError(f"input {name} must be a number") from exc
    if value_type in {"array", "object"}:
        expected = list if value_type == "array" else dict
        if isinstance(value, str):
            # Tool arguments regularly arrive as JSON-encoded strings even when
            # the schema declares an object/array; accept both wire shapes.
            try:
                value = json.loads(value)
            except ValueError as exc:
                raise DagWorkflowExecutionError(
                    f"input {name} must be a JSON {value_type}"
                ) from exc
        if not isinstance(value, expected):
            raise DagWorkflowExecutionError(f"input {name} must be an {value_type}")
        return value
    return value


def validate_inputs(graph: dict[str, Any], arguments: dict[str, Any]) -> dict[str, Any]:
    start = next(node for node in graph["nodes"] if node["type"] == "start")
    result: dict[str, Any] = {}
    for item in start["config"].get("inputs") or []:
        name = item["name"]
        if name in arguments and arguments[name] is not None:
            result[name] = _coerce_input(arguments[name], item["type"], name)
        elif item.get("default") is not None:
            result[name] = item["default"]
        elif item.get("required"):
            raise DagWorkflowExecutionError(f"missing required input: {name}")
    return result


class DagWorkflowExecutor:
    def __init__(
        self,
        repository: DagWorkflowRepository,
        internal_capabilities: InternalCapabilityService,
        employee_policy: Any = None,
    ) -> None:
        self._repository = repository
        self._internal = internal_capabilities
        self._employee_policy = employee_policy

    async def execute(
        self,
        *,
        definition: dict[str, Any],
        graph: dict[str, Any],
        arguments: dict[str, Any],
        context: CapabilityExecutionContext,
        source: str = "model",
        timeout_ms: int = 300_000,
        run_id: str | None = None,
        cancel_event: Any = None,
    ) -> dict[str, Any]:
        inputs = validate_inputs(graph, arguments)
        run_id = run_id or uuid4().hex
        await self._repository.create_run(
            run_id=run_id,
            main_id=context.tenant_id,
            user_id=context.user_id,
            definition_id=str(definition.get("definition_id") or ""),
            definition_name=str(definition.get("name") or ""),
            definition_version=int(definition.get("published_version") or 0),
            source=source,
            conversation_id=context.conversation_id,
            inputs=inputs,
        )
        started = _now()
        try:
            outputs = await asyncio.wait_for(
                self._run_graph(
                    graph=graph, inputs=inputs, context=context, run_id=run_id,
                    cancel_event=cancel_event, source=source,
                ),
                timeout=max(1, timeout_ms) / 1000,
            )
        except asyncio.TimeoutError as exc:
            await self._repository.finish_run(
                run_id, context.tenant_id, status="failed", error="workflow timed out",
                if_status="running",
            )
            raise DagWorkflowExecutionError("workflow timed out") from exc
        except (asyncio.CancelledError, DagWorkflowCancelled):
            await self._repository.finish_run(
                run_id, context.tenant_id, status="cancelled", error="workflow cancelled",
                if_status="running",
            )
            raise
        except Exception as exc:
            await self._repository.finish_run(
                run_id, context.tenant_id, status="failed", error=str(exc)[:2000],
                if_status="running",
            )
            raise
        await self._repository.finish_run(
            run_id, context.tenant_id, status="completed", outputs=outputs,
            if_status="running",
        )
        return {
            "success": True,
            "status": "completed",
            "runId": run_id,
            "outputs": outputs,
            "durationMs": int((_now() - started).total_seconds() * 1000),
        }

    async def _run_graph(
        self,
        *,
        graph: dict[str, Any],
        inputs: dict[str, Any],
        context: CapabilityExecutionContext,
        run_id: str,
        cancel_event: Any = None,
        source: str = "model",
    ) -> dict[str, Any]:
        node_by_id = {node["id"]: node for node in graph["nodes"]}
        outgoing: dict[str, list[dict[str, Any]]] = {node_id: [] for node_id in node_by_id}
        for edge in graph["edges"]:
            outgoing[edge["source"]].append(edge)
        start = next(node for node in graph["nodes"] if node["type"] == "start")
        executed: set[str] = set()
        taken_edges: set[tuple[str, str, str]] = set()
        node_outputs: dict[str, Any] = {}
        variables: dict[str, Any] = {}
        end_outputs: dict[str, Any] = {}
        sequence = 0

        for node in _topological_order(graph):
            node_id = node["id"]
            if node_id in executed:
                continue
            if node_id != start["id"] and not any(
                (edge["source"], node_id, edge["sourcePort"]) in taken_edges
                for edge in graph["edges"] if edge["target"] == node_id
            ):
                continue
            if _is_cancelled(context) or bool(
                cancel_event is not None and getattr(cancel_event, "is_set", lambda: False)()
            ):
                raise DagWorkflowCancelled()
            executed.add(node_id)
            if node["type"] == "start":
                value: Any = dict(inputs)
            else:
                sequence += 1
                value = await self._run_node(
                    node=node,
                    scope=self._scope(start["id"], node_outputs, variables, inputs),
                    context=context,
                    run_id=run_id,
                    sequence=sequence,
                    source=source,
                )
            node_outputs[node_id] = value
            if node["type"] == "variable":
                variables[node["config"]["name"]] = value.get("value")
            if node["type"] == "end":
                end_outputs.update(value.get("outputs") or {})
                continue
            branch = "default"
            if node["type"] == "condition":
                branch = "true" if bool((value or {}).get("result")) else "false"
            for edge in outgoing.get(node_id, []):
                if node["type"] == "condition" and edge["sourcePort"] != branch:
                    continue
                taken_edges.add((edge["source"], edge["target"], edge["sourcePort"]))

        if not end_outputs:
            raise DagWorkflowExecutionError("workflow completed without reaching an end node")
        return end_outputs

    def _scope(
        self,
        start_id: str,
        node_outputs: dict[str, Any],
        variables: dict[str, Any],
        inputs: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            **node_outputs,
            "inputs": inputs,
            "start": node_outputs.get(start_id) or inputs,
            "vars": variables,
        }

    async def _run_node(
        self,
        *,
        node: dict[str, Any],
        scope: dict[str, Any],
        context: CapabilityExecutionContext,
        run_id: str,
        sequence: int,
        source: str = "model",
    ) -> Any:
        started = _now()
        output: Any = None
        try:
            if node["type"] == "llm":
                output = await self._run_llm(node, scope, context)
            elif node["type"] == "tool":
                output = await self._run_tool(node, scope, context, source=source)
            elif node["type"] == "condition":
                output = {"result": self._evaluate_condition(node["config"], scope)}
            elif node["type"] == "variable":
                output = {"value": self._render(node["config"].get("value"), scope)}
            elif node["type"] == "parallel":
                output = {}
            elif node["type"] == "end":
                output = {"outputs": self._render_outputs(node["config"], scope)}
            elif node["type"] in PASSTHROUGH_NODE_TYPES:
                output = self._render_generic(node["config"], scope)
            else:
                raise DagWorkflowExecutionError(f"unsupported node type: {node['type']}")
        except (asyncio.CancelledError, DagWorkflowCancelled):
            raise
        except Exception as exc:
            message = str(exc)[:2000] or exc.__class__.__name__
            await self._repository.add_node_result(
                run_id=run_id, main_id=context.tenant_id, sequence=sequence,
                node_id=node["id"], node_type=node["type"], title=node.get("title") or node["id"],
                status="failed", started_at=started, ended_at=_now(), output=None, error=message,
            )
            await self._publish(context, {
                "type": "dagflow.node.failed", "runId": run_id, "nodeId": node["id"],
                "title": node.get("title") or node["id"], "error": message,
            })
            if isinstance(exc, DagWorkflowExecutionError):
                raise
            raise DagWorkflowExecutionError(message, node_id=node["id"]) from exc
        await self._repository.add_node_result(
            run_id=run_id, main_id=context.tenant_id, sequence=sequence,
            node_id=node["id"], node_type=node["type"], title=node.get("title") or node["id"],
            status="completed", started_at=started, ended_at=_now(), output=output,
        )
        await self._publish(context, {
            "type": "dagflow.node.completed", "runId": run_id, "nodeId": node["id"],
            "title": node.get("title") or node["id"],
        })
        return output

    def _render_generic(self, config: dict[str, Any], scope: dict[str, Any]) -> dict[str, Any]:
        """Placeholder behaviour until a node type gets a dedicated implementation.

        Renders an optional template so downstream expressions keep working;
        otherwise returns an empty result and lets the flow continue.
        """
        for key in ("text", "output", "value"):
            raw = config.get(key)
            if isinstance(raw, str) and raw:
                return {key: self._render(raw, scope)}
        return {}

    async def _run_llm(
        self, node: dict[str, Any], scope: dict[str, Any], context: CapabilityExecutionContext,
    ) -> dict[str, Any]:
        config = node["config"]
        model_instance_id = str(config.get("modelInstanceId") or context.model_instance_id or "")
        if model_instance_id:
            model_config = await get_model_config(model_instance_id, context.tenant_id)
        else:
            model_config = await get_default_model_config(context.tenant_id)
        if not model_config:
            raise DagWorkflowExecutionError("no chat model is configured")
        prompt = str(self._render(config.get("prompt") or "", scope))
        system_prompt = str(self._render(config.get("systemPrompt") or "", scope))
        messages: list[Message] = []
        if system_prompt.strip():
            messages.append(Message(role=Role.SYSTEM, content=system_prompt))
        messages.append(Message(role=Role.USER, content=prompt))
        previous = set_request_context({
            "main_id": context.tenant_id,
            "user_id": context.user_id,
            "configured_model": model_config,
        })
        try:
            client = build_llm_client_from_config(
                model_config,
                streaming=False,
                intent="chat",
                stage=f"dagflow:{node['id']}",
                node_id=node["id"],
                output_spec={
                    "main_id": context.tenant_id,
                    "user_id": context.user_id,
                    "conversation_id": context.conversation_id,
                },
            )
            response = await client.ainvoke(
                messages,
                temperature=float(config.get("temperature") or 0.7),
                max_tokens=int(config.get("maxTokens") or 2000),
            )
        finally:
            reset_request_context(previous)
        content = response.content
        if not isinstance(content, str):
            content = json.dumps(content, ensure_ascii=False, default=str)
        if config.get("parseJson"):
            try:
                content = json.loads(content)
            except ValueError:
                pass
        return {str(config.get("outputKey") or "text"): content}

    async def _run_tool(
        self, node: dict[str, Any], scope: dict[str, Any], context: CapabilityExecutionContext,
        *, source: str = "model",
    ) -> dict[str, Any]:
        config = node["config"]
        capability_ref = str(config.get("capabilityRef") or "")
        arguments = self._render(config.get("arguments") or {}, scope)
        if not isinstance(arguments, dict):
            raise DagWorkflowExecutionError("tool arguments must resolve to an object")
        # A workflow is an execution envelope, not a policy bypass: the nested
        # capability still obeys organization execution access and the caller's
        # effective employee policy.
        if not await execution_is_allowed(
            main_id=context.tenant_id, user_id=context.user_id, capability=capability_ref,
        ):
            raise DagWorkflowExecutionError("capability is disabled by organization policy")
        # An administrator's test run has no end-user position assignment, so
        # employee policy cannot be evaluated meaningfully there. Organization
        # execution access above still applies, and model-invoked runs enforce
        # employee policy exactly like the rest of the capability layer.
        if source != "test" and self._employee_policy is not None:
            policy = await self._employee_policy.resolve(context.tenant_id, context.user_id)
            if not policy.allows_internal(capability_ref):
                raise DagWorkflowExecutionError("capability is not permitted for this employee")
        child = context.model_copy(update={"model_instance_id": context.model_instance_id})
        result = await self._internal.execute(capability_ref, arguments, child)
        if result.get("success") is False:
            raise DagWorkflowExecutionError(str(result.get("message") or "tool node failed"))
        return {"result": result}

    def _evaluate_condition(self, config: dict[str, Any], scope: dict[str, Any]) -> bool:
        left = self._render(config.get("left"), scope)
        right = self._render(config.get("right"), scope)
        operator = str(config.get("operator") or "equals")
        assert operator in CONDITION_OPERATORS
        if operator == "equals":
            return left == right or str(left) == str(right)
        if operator == "not_equals":
            return not (left == right or str(left) == str(right))
        if operator == "contains":
            if isinstance(left, (list, tuple, set, dict)):
                return right in left
            return str(right) in str(left)
        if operator == "not_contains":
            return not self._evaluate_condition({"left": left, "operator": "contains", "right": right}, {})
        if operator == "is_empty":
            return left is None or left == "" or left == [] or left == {}
        if operator == "is_not_empty":
            return not self._evaluate_condition({"left": left, "operator": "is_empty", "right": ""}, {})
        try:
            left_number = float(left)
            right_number = float(right)
        except (TypeError, ValueError):
            left_number = right_number = 0.0
        if operator == "gt":
            return left_number > right_number
        if operator == "gte":
            return left_number >= right_number
        if operator == "lt":
            return left_number < right_number
        if operator == "lte":
            return left_number <= right_number
        return False

    def _render_outputs(self, config: dict[str, Any], scope: dict[str, Any]) -> dict[str, Any]:
        outputs: dict[str, Any] = {}
        for item in config.get("outputs") or []:
            outputs[item["name"]] = self._render(item.get("value"), scope)
        return outputs

    def _render(self, value: Any, scope: dict[str, Any]) -> Any:
        if isinstance(value, dict):
            return {key: self._render(item, scope) for key, item in value.items()}
        if isinstance(value, list):
            return [self._render(item, scope) for item in value]
        if not isinstance(value, str):
            return value
        whole = _TEMPLATE.fullmatch(value)
        if whole:
            resolved = self._resolve(whole.group(1), scope)
            return "" if resolved is _MISSING else resolved

        def replace(match: re.Match[str]) -> str:
            resolved = self._resolve(match.group(1), scope)
            if resolved is _MISSING:
                return ""
            if isinstance(resolved, (dict, list)):
                return json.dumps(resolved, ensure_ascii=False, default=str)
            if resolved is None:
                return ""
            return str(resolved)

        return _TEMPLATE.sub(replace, value)

    @staticmethod
    def _resolve(path: str, scope: dict[str, Any]) -> Any:
        current: Any = scope
        for part in path.split("."):
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                return _MISSING
        return current

    async def _publish(self, context: CapabilityExecutionContext, event: dict[str, Any]) -> None:
        try:
            await context.publish_progress(event)
        except Exception:
            return


_MISSING = object()
