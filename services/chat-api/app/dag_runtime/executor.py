"""Server-side executor for administrator-authored DAG workflows.

Execution is deterministic and sequential in topological order. A condition
node activates only one outgoing port; a node with several incoming edges runs
once when the first active predecessor reaches it (an OR-merge). Loop/batch
containers execute their body (nodes whose config.parentId points at the
container) once per iteration, with break/continue nodes controlling the body
iteration; the flattened graph stays acyclic and easy to audit.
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

from .graph import CONDITION_OPERATORS, PASSTHROUGH_NODE_TYPES, parse_param_type
from .repository import DagWorkflowRepository

_TEMPLATE = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_.\-\[\]]*)\s*\}\}")

# Wraps the Coze-style ``async def main(params)`` code node contract into the
# sandbox script plugin ``run(inputs, context)`` entry point.
_CODE_NODE_WRAPPER = """
def run(inputs, context):  # noqa: F811
    import asyncio as _asyncio
    import inspect as _inspect
    _inputs = inputs if isinstance(inputs, dict) else {}
    _params = _inputs.get("params")
    if _params is None:
        _data = _inputs.get("data")
        _params = (_data or {}).get("params") if isinstance(_data, dict) else {}
    if not isinstance(_params, dict):
        _params = {}
    _main = globals().get("main")
    if not callable(_main):
        return {"data": {}}
    _result = _main(_params)
    if _inspect.isawaitable(_result):
        try:
            _loop = _asyncio.get_event_loop()
        except RuntimeError:
            _loop = _asyncio.new_event_loop()
        _result = _loop.run_until_complete(_result)
    if _result is None:
        _result = {}
    if not isinstance(_result, dict):
        _result = {"output": _result}
    return {"data": _result}
"""


class DagWorkflowExecutionError(RuntimeError):
    def __init__(self, message: str, *, node_id: str = "") -> None:
        super().__init__(message)
        self.node_id = node_id


class DagWorkflowCancelled(Exception):
    """Raised when the owning turn cancels the run between nodes."""


class _LoopBreak(Exception):
    """Internal control-flow signal emitted by a break-loop node."""


class _LoopContinue(Exception):
    """Internal control-flow signal emitted by a continue-loop node."""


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


_GENERIC_INPUT_TYPE = re.compile(r"^(array|file)<([a-z_]+)>$")


def _coerce_input(value: Any, value_type: str, name: str) -> Any:
    value_type = str(value_type or "string").strip().lower()
    generic = _GENERIC_INPUT_TYPE.fullmatch(value_type)
    if generic:
        base, element = generic.groups()
        if base == "array":
            if isinstance(value, str):
                try:
                    value = json.loads(value)
                except ValueError as exc:
                    raise DagWorkflowExecutionError(f"input {name} must be a JSON array") from exc
            if not isinstance(value, list):
                raise DagWorkflowExecutionError(f"input {name} must be an array")
            if element == "object":
                coerced = []
                for item in value:
                    if isinstance(item, str):
                        try:
                            item = json.loads(item)
                        except ValueError as exc:
                            raise DagWorkflowExecutionError(
                                f"input {name} items must be objects"
                            ) from exc
                    if not isinstance(item, dict):
                        raise DagWorkflowExecutionError(f"input {name} items must be objects")
                    coerced.append(item)
                return coerced
            return [_coerce_input(item, element, name) for item in value]
        # File<T> accepts a URL/file descriptor or a string representation.
        if isinstance(value, str):
            return value
        if isinstance(value, dict):
            return value
        raise DagWorkflowExecutionError(f"input {name} must be a file")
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
    if value_type == "time":
        if isinstance(value, str):
            return value.strip()
        if hasattr(value, "isoformat"):
            return value.isoformat()
        return str(value)
    if value_type == "file":
        return value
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
    result: dict[str, Any] = {}
    seen: set[str] = set()
    for start in graph["nodes"]:
        if start["type"] != "start":
            continue
        for item in start["config"].get("inputs") or []:
            name = item["name"]
            if name in seen:
                continue
            seen.add(name)
            if name in arguments and arguments[name] is not None:
                result[name] = _coerce_input(arguments[name], item["type"], name)
            elif item.get("default") is not None:
                result[name] = item["default"]
            elif item.get("required"):
                raise DagWorkflowExecutionError(f"missing required input: {name}")
    return result


def _strip_json_fence(text: str) -> str:
    value = str(text or "").strip()
    if value.startswith("```"):
        lines = value.splitlines()
        if lines and lines[0].strip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        value = "\n".join(lines).strip()
    return value


def _default_output_value(value_type: str, element: str | None = None) -> Any:
    base, parsed_element = parse_param_type(value_type)
    element = element or parsed_element
    if base == "integer":
        return 0
    if base == "number":
        return 0.0
    if base == "boolean":
        return False
    if base == "array":
        return []
    if base == "object":
        return {}
    return ""


def _coerce_output_value(
    value: Any,
    value_type: str,
    name: str,
    children: list[dict[str, Any]] | None = None,
) -> Any:
    """Coerce an execution value to the output parameter type declared in UI."""
    if not value_type:
        return value
    base, element = parse_param_type(value_type)
    if base == "string":
        if value is None:
            return ""
        if isinstance(value, str):
            return value
        return json.dumps(value, ensure_ascii=False, default=str)
    if base == "integer":
        try:
            return int(value)
        except (TypeError, ValueError) as exc:
            try:
                return int(float(value))
            except (TypeError, ValueError):
                raise DagWorkflowExecutionError(f"output {name} must be an integer") from exc
    if base == "number":
        try:
            return float(value)
        except (TypeError, ValueError) as exc:
            raise DagWorkflowExecutionError(f"output {name} must be a number") from exc
    if base == "boolean":
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in {"true", "1", "yes", "on"}
        return bool(value)
    if base == "time":
        if isinstance(value, str):
            return value.strip()
        if hasattr(value, "isoformat"):
            return value.isoformat()
        return str(value)
    if base == "object":
        if value is None:
            return {}
        if isinstance(value, str):
            try:
                value = json.loads(_strip_json_fence(value))
            except ValueError as exc:
                raise DagWorkflowExecutionError(f"output {name} must be a JSON object") from exc
        if not isinstance(value, dict):
            raise DagWorkflowExecutionError(f"output {name} must be an object")
        if children:
            for child in children:
                child_name = str(child.get("name") or "")
                if child_name and child_name in value:
                    value[child_name] = _coerce_output_value(
                        value[child_name],
                        str(child.get("type") or ""),
                        f"{name}.{child_name}",
                        child.get("children") if isinstance(child.get("children"), list) else None,
                    )
        return value
    if base == "array":
        if value is None:
            return []
        if isinstance(value, str):
            try:
                value = json.loads(_strip_json_fence(value))
            except ValueError as exc:
                raise DagWorkflowExecutionError(f"output {name} must be a JSON array") from exc
        if not isinstance(value, list):
            raise DagWorkflowExecutionError(f"output {name} must be an array")
        if element:
            coerced: list[Any] = []
            for index, item in enumerate(value):
                if element == "object":
                    coerced.append(_coerce_output_value(item, "object", f"{name}[{index}]", children))
                else:
                    coerced.append(_coerce_output_value(item, element, f"{name}[{index}]"))
            return coerced
        return value
    if base == "file":
        return value
    return value


def _extract_reasoning_content(response: Any) -> str:
    candidates: list[Any] = [response, getattr(response, "message", None), getattr(response, "raw_response", None)]
    raw = getattr(response, "raw_response", None)
    if raw is not None:
        for attr in ("additional_kwargs", "response_metadata"):
            extra = getattr(raw, attr, None)
            if extra is None and isinstance(raw, dict):
                extra = raw.get(attr)
            if extra is not None:
                candidates.append(extra)
    for candidate in candidates:
        if candidate is None:
            continue
        for key in ("reasoning_content", "reasoning"):
            if isinstance(candidate, dict):
                value = candidate.get(key)
            else:
                value = getattr(candidate, key, None)
            if value:
                if isinstance(value, str):
                    return value
                return json.dumps(value, ensure_ascii=False, default=str)
    return ""


def _is_object_output_schema(row: dict[str, Any]) -> bool:
    base, element = parse_param_type(row.get("type"))
    if base == "object":
        return True
    if base == "array":
        return element == "object" or bool(row.get("children"))
    return False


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
        nodes = graph["nodes"]
        node_by_id = {node["id"]: node for node in nodes}
        ordered = _topological_order(graph)
        outgoing: dict[str, list[dict[str, Any]]] = {node_id: [] for node_id in node_by_id}
        incoming: dict[str, list[dict[str, Any]]] = {node_id: [] for node_id in node_by_id}
        for edge in graph["edges"]:
            outgoing.setdefault(edge["source"], []).append(edge)
            incoming.setdefault(edge["target"], []).append(edge)
        start = next(node for node in nodes if node["type"] == "start")
        start_id = start["id"]
        parent_of: dict[str, str] = {}
        children: dict[str, list[str]] = {}
        for node in nodes:
            raw_parent = (node.get("config") or {}).get("parentId")
            parent = str(raw_parent or "").strip()
            parent_of[node["id"]] = parent if parent in node_by_id else ""
            if parent_of[node["id"]]:
                children.setdefault(parent, []).append(node["id"])

        node_outputs: dict[str, Any] = {}
        variables: dict[str, Any] = {}
        end_outputs: dict[str, Any] = {}
        state = {"sequence": 0}

        def cancelled() -> bool:
            return _is_cancelled(context) or bool(
                cancel_event is not None and getattr(cancel_event, "is_set", lambda: False)()
            )

        def base_scope() -> dict[str, Any]:
            return self._scope(start_id, node_outputs, variables, inputs)

        def apply_variables(node: dict[str, Any], value: Any) -> None:
            node_type = node["type"]
            if node_type == "variable":
                var_name = str(node["config"].get("name") or "")
                if var_name and isinstance(value, dict):
                    variables[var_name] = value.get("value")
                for group in node["config"].get("groups") or []:
                    group_name = str(group.get("name") or "")
                    if group_name and isinstance(value, dict) and group_name in value:
                        variables[group_name] = value.get(group_name)
            elif node_type == "setvariable":
                if isinstance(value, dict):
                    for key, item in value.items():
                        if key:
                            variables[str(key)] = item

        def clear_body_outputs(container_id: str) -> None:
            for child_id in children.get(container_id, []):
                node_outputs.pop(child_id, None)
                clear_body_outputs(child_id)

        def finish_container(config: dict[str, Any], scope: dict[str, Any], results: list[Any]) -> dict[str, Any]:
            output: dict[str, Any] = {}
            outputs_cfg = config.get("outputs") if isinstance(config.get("outputs"), list) else []
            for row in outputs_cfg:
                if not isinstance(row, dict):
                    continue
                name = str(row.get("name") or "").strip()
                if not name:
                    continue
                raw = row.get("value")
                empty = raw is None or (isinstance(raw, str) and not raw.strip())
                if empty and name in {"output", "result"}:
                    value: Any = results
                else:
                    value = self._render(raw, scope)
                if row.get("type"):
                    try:
                        value = _coerce_output_value(
                            value, str(row.get("type")), name,
                            row.get("children") if isinstance(row.get("children"), list) else None,
                        )
                    except DagWorkflowExecutionError:
                        # A loop/batch aggregate may hold heterogeneous items;
                        # keep the collected values rather than failing the run.
                        pass
                output[name] = value
            if not output:
                output = {"output": results}
            return output

        def iteration_result(
            executed_ids: set[str], body_ids: list[str], container_id: str,
        ) -> Any:
            body_set = set(body_ids)
            container_config = (node_by_id.get(container_id) or {}).get("config") or {}
            linked_exits: list[str] = []
            for link in container_config.get("bodyEndLinks") or []:
                if not isinstance(link, dict):
                    continue
                source = str(link.get("source") or "")
                if source not in executed_ids or source not in body_set:
                    continue
                source_node = node_by_id.get(source) or {}
                if source_node.get("type") == "condition":
                    branch = "true" if bool((node_outputs.get(source) or {}).get("result")) else "false"
                    port = str(link.get("sourcePort") or "default")
                    if port in {"true", "false"} and port != branch:
                        continue
                if source not in linked_exits:
                    linked_exits.append(source)
            exits = [
                nid for nid in body_ids
                if nid in executed_ids
                and node_by_id[nid]["type"] not in {"break", "continue", "end"}
                and not any(edge["target"] in body_set for edge in outgoing.get(nid, []))
            ]
            if linked_exits:
                exits = linked_exits
            if not exits:
                candidates = [
                    nid for nid in body_ids
                    if nid in executed_ids and node_by_id[nid]["type"] not in {"break", "continue"}
                ]
                exits = candidates[-1:] if candidates else []
            if not exits:
                return None
            values = {nid: node_outputs.get(nid) for nid in exits}
            if len(values) == 1:
                only = next(iter(values.values()))
                if isinstance(only, dict) and len(only) == 1:
                    return next(iter(only.values()))
                return only
            return values

        async def run_body(container_node: dict[str, Any], scope: dict[str, Any]) -> dict[str, Any]:
            cid = container_node["id"]
            config = container_node.get("config") if isinstance(container_node.get("config"), dict) else {}
            body_ids = list(children.get(cid, []))
            entry_ids = {
                edge["target"] for edge in graph["edges"]
                if edge["source"] == cid and edge["target"] in set(body_ids)
            }
            entry_arg = entry_ids if entry_ids else None
            results: list[Any] = []
            if not body_ids:
                return finish_container(config, scope, results)
            for row in config.get("variableParameters") or []:
                if isinstance(row, dict):
                    name = str(row.get("name") or "").strip()
                    if name:
                        variables[name] = self._render(row.get("value"), scope)
            mode = "batch" if container_node["type"] == "batch" else "loop"
            if mode == "loop":
                items = self._resolve_loop_items(config, scope)
            else:
                items = self._resolve_batch_items(config, scope)
            last_extra: dict[str, Any] = {}
            for index, item in enumerate(items):
                if cancelled():
                    raise DagWorkflowCancelled()
                clear_body_outputs(cid)
                seed_scope = {
                    **scope,
                    "index": index,
                    "item": item,
                    "iter": index,
                    mode: {"index": index, "item": item},
                    cid: {"index": index, "item": item, "vars": variables},
                }
                iter_inputs = self._render_param_rows(config.get("inputParameters"), seed_scope)
                seed_scope[cid].update(iter_inputs)
                seed_scope[mode].update(iter_inputs)
                body_scope = {
                    "index": index,
                    "item": item,
                    "iter": index,
                    **iter_inputs,
                    mode: dict(seed_scope[mode]),
                    cid: dict(seed_scope[cid]),
                }
                last_extra = body_scope
                try:
                    executed_ids = await run_scope(body_ids, entry_arg, body_scope)
                except _LoopContinue:
                    continue
                except _LoopBreak:
                    value = iteration_result(executed_ids, body_ids, cid)
                    if value is not None:
                        results.append(value)
                    break
                value = iteration_result(executed_ids, body_ids, cid)
                if value is not None:
                    results.append(value)
            final_scope = {**self._scope(start_id, node_outputs, variables, inputs), **last_extra}
            return finish_container(config, final_scope, results)

        async def execute_node(node: dict[str, Any], scope: dict[str, Any]) -> Any:
            node_id = node["id"]
            if node["type"] == "start":
                value: Any = dict(inputs)
            else:
                state["sequence"] += 1
                value = await self._run_node(
                    node=node,
                    scope=scope,
                    context=context,
                    run_id=run_id,
                    sequence=state["sequence"],
                    source=source,
                    body_runner=run_body,
                )
            node_outputs[node_id] = value
            apply_variables(node, value)
            if node["type"] == "end":
                end_outputs.update((value or {}).get("outputs") or {})
            return value

        async def run_scope(
            scope_ids: set[str],
            entry_ids: set[str] | None,
            extra_scope: dict[str, Any] | None = None,
        ) -> set[str]:
            taken: set[tuple[str, str, str]] = set()
            executed_here: set[str] = set()
            if entry_ids is None:
                entry_ids = {
                    nid for nid in scope_ids
                    if not any(edge["source"] in scope_ids for edge in incoming.get(nid, []))
                }
                if start_id in scope_ids:
                    entry_ids.add(start_id)
            for node in ordered:
                node_id = node["id"]
                if node_id not in scope_ids:
                    continue
                if node_id != start_id and node_id not in entry_ids:
                    if not any(
                        (edge["source"], node_id, edge["sourcePort"]) in taken
                        for edge in incoming.get(node_id, [])
                    ):
                        continue
                if cancelled():
                    raise DagWorkflowCancelled()
                scope = {**base_scope(), **(extra_scope or {})}
                value = await execute_node(node, scope)
                executed_here.add(node_id)
                branch = "default"
                if node["type"] == "condition":
                    branch = "true" if bool((value or {}).get("result")) else "false"
                for edge in outgoing.get(node_id, []):
                    if edge["target"] not in scope_ids:
                        continue
                    if node["type"] == "condition" and edge["sourcePort"] != branch:
                        continue
                    taken.add((edge["source"], edge["target"], edge["sourcePort"]))
            return executed_here

        top_level_ids = {node["id"] for node in nodes if not parent_of.get(node["id"])}
        try:
            await run_scope(top_level_ids, None, None)
        except (_LoopBreak, _LoopContinue):
            pass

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
        body_runner: Any = None,
    ) -> Any:
        started = _now()
        output: Any = None
        policy = self._error_policy(node.get("config") or {})
        attempts = 1 + (policy["retries"] if policy else 0)
        last_error: Exception | None = None
        try:
            for attempt in range(attempts):
                try:
                    coroutine = self._dispatch_node(
                        node=node, scope=scope, context=context, source=source, body_runner=body_runner,
                    )
                    if policy and policy.get("timeout"):
                        output = await asyncio.wait_for(coroutine, timeout=policy["timeout"])
                    else:
                        output = await coroutine
                    last_error = None
                    break
                except (asyncio.CancelledError, DagWorkflowCancelled, _LoopBreak, _LoopContinue):
                    raise
                except Exception as exc:  # noqa: BLE001 - policy decides retry/fallback
                    last_error = exc
                    if attempt + 1 < attempts:
                        continue
                    if policy and policy.get("handle") in {"return", "ignore"}:
                        if policy["handle"] == "return":
                            fallback = self._render(policy.get("fallback") or {}, scope)
                            output = fallback if isinstance(fallback, dict) else {}
                        else:
                            output = {}
                        await self._repository.add_node_result(
                            run_id=run_id, main_id=context.tenant_id, sequence=sequence,
                            node_id=node["id"], node_type=node["type"], title=node.get("title") or node["id"],
                            status="completed", started_at=started, ended_at=_now(), output=output,
                            error=None,
                        )
                        await self._publish(context, {
                            "type": "dagflow.node.completed", "runId": run_id, "nodeId": node["id"],
                            "title": node.get("title") or node["id"], "fallback": True,
                        })
                        return output
                    raise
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
        if node["type"] == "break":
            raise _LoopBreak()
        if node["type"] == "continue":
            raise _LoopContinue()
        return output

    async def _dispatch_node(
        self,
        *,
        node: dict[str, Any],
        scope: dict[str, Any],
        context: CapabilityExecutionContext,
        source: str = "model",
        body_runner: Any = None,
    ) -> Any:
        node_type = node["type"]
        config = node.get("config") if isinstance(node.get("config"), dict) else {}
        if node_type == "llm":
            return await self._run_llm(node, scope, context)
        if node_type == "tool":
            return await self._run_tool(node, scope, context, source=source)
        if node_type == "condition":
            return {"result": self._evaluate_condition(config, scope)}
        if node_type == "intent":
            return self._run_intent(config, scope)
        if node_type == "variable":
            return self._run_variable(config, scope)
        if node_type == "input":
            return self._run_input(config, scope)
        if node_type == "setvariable":
            return self._run_setvariable(config, scope)
        if node_type == "code":
            return await self._run_code(node, scope, context)
        if node_type in {"loop", "batch"}:
            if body_runner is not None:
                return await body_runner(node, scope)
            return self._render_generic(config, scope)
        if node_type == "break":
            return {"break": True}
        if node_type == "continue":
            return {"continue": True}
        if node_type == "text":
            return self._run_text(config, scope)
        if node_type == "json":
            return self._run_json(config, scope)
        if node_type == "parallel":
            return self._run_parallel(config, scope)
        if node_type == "knowledge":
            return await self._run_knowledge(node, scope, context, source=source)
        if node_type == "http":
            return await self._run_http(config, scope)
        if node_type == "database":
            return self._run_database(config, scope)
        if node_type == "question":
            return self._run_question(config, scope)
        if node_type == "subworkflow":
            return await self._run_subworkflow(node, scope, context, source=source)
        if node_type == "end":
            return {"outputs": self._render_outputs(config, scope)}
        if node_type == "output":
            return {
                "outputs": self._render_outputs(config, scope),
                "content": self._render(config.get("content") or "", scope),
            }
        if node_type in PASSTHROUGH_NODE_TYPES:
            return self._render_generic(config, scope)
        raise DagWorkflowExecutionError(f"unsupported node type: {node_type}")

    def _error_policy(self, config: dict[str, Any]) -> dict[str, Any] | None:
        raw = config.get("settingOnError")
        if not isinstance(raw, dict):
            return None
        raw_handle = raw.get("handleType")
        handle = str(raw_handle or "").strip().lower()
        if handle in {"返回", "return"}:
            handle = "return"
        elif handle in {"忽略", "ignore"}:
            handle = "ignore"
        elif handle in {"中断", "interrupt"}:
            handle = "interrupt"
        open_flag = bool(raw.get("settingOnErrorIsOpen"))
        retry_raw = raw.get("retryTimes")
        if retry_raw is None:
            retry_raw = raw.get("retry")
        if isinstance(retry_raw, str) and retry_raw.strip().lower() in {"none", "", "0"}:
            retries = 0
        else:
            retries = max(0, min(3, self._int_value(retry_raw, 0)))
        timeout_raw = raw.get("timeout")
        timeout: float | None = None
        try:
            candidate = float(timeout_raw) if timeout_raw not in (None, "") else 0.0
            if candidate > 0:
                timeout = max(1.0, min(3600.0, candidate))
        except (TypeError, ValueError):
            timeout = None
        # ExceptionSettings persists timeout/retry fields without a handleType
        # unless the user changes the dropdown; in that case the UI default is
        # "interrupt".
        if not open_flag and not handle and not retries and timeout is None:
            return None
        if not handle:
            handle = "return" if open_flag else "interrupt"
        if handle not in {"return", "ignore", "interrupt"}:
            handle = "interrupt"
        fallback: dict[str, Any] = {}
        default_raw = raw.get("defaultContent")
        if default_raw in (None, ""):
            default_raw = raw.get("json")
        if isinstance(default_raw, dict):
            fallback = dict(default_raw)
        elif isinstance(default_raw, str) and default_raw.strip():
            try:
                parsed = json.loads(_strip_json_fence(default_raw))
            except ValueError:
                parsed = None
            if isinstance(parsed, dict):
                fallback = parsed
        return {
            "handle": handle,
            "retries": retries,
            "timeout": timeout,
            "fallback": fallback,
        }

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

    @staticmethod
    def _int_value(value: Any, fallback: int) -> int:
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return fallback

    def _as_list(self, value: Any) -> list[Any]:
        if isinstance(value, list):
            return value
        if value is None or value == "":
            return []
        if isinstance(value, str):
            text = value.strip()
            if text.startswith("[") or text.startswith("{"):
                try:
                    parsed = json.loads(text)
                except ValueError:
                    parsed = None
                if parsed is not None:
                    return self._as_list(parsed)
            return [value]
        if isinstance(value, dict):
            return [value]
        return [value]

    def _loop_raw_items(self, config: dict[str, Any], scope: dict[str, Any]) -> Any:
        raw = config.get("items")
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            params = config.get("inputParameters")
            if isinstance(params, list) and params and isinstance(params[0], dict):
                raw = params[0].get("value")
        return self._render(raw, scope)

    def _resolve_loop_items(self, config: dict[str, Any], scope: dict[str, Any]) -> list[Any]:
        loop_type = str(config.get("loopType") or "array").strip().lower()
        max_raw = config.get("maxIterations")
        if max_raw is None:
            max_raw = config.get("loopCount")
        max_iter = max(0, min(1000, self._int_value(self._render(max_raw, scope) if max_raw is not None else 10, 10)))
        if loop_type == "count":
            count_raw = config.get("loopCount")
            if count_raw is None:
                count_raw = config.get("maxIterations")
            count = self._int_value(self._render(count_raw, scope) if count_raw is not None else max_iter, max_iter)
            return list(range(max(0, min(1000, count))))
        if loop_type in {"infinite", "condition"}:
            return [None] * max(1, max_iter or 10)
        return self._as_list(self._loop_raw_items(config, scope))[:1000]

    def _resolve_batch_items(self, config: dict[str, Any], scope: dict[str, Any]) -> list[Any]:
        items = self._as_list(self._loop_raw_items(config, scope))
        raw_limit = config.get("batchSize")
        limit = max(1, min(1000, self._int_value(self._render(raw_limit, scope) if raw_limit is not None else 10, 10)))
        return items[:limit]

    def _run_input(self, config: dict[str, Any], scope: dict[str, Any]) -> dict[str, Any]:
        rows = config.get("inputs") if isinstance(config.get("inputs"), list) else []
        if not rows and isinstance(config.get("inputParameters"), list):
            rows = config.get("inputParameters")
        result: dict[str, Any] = {}
        for row in rows:
            if not isinstance(row, dict):
                continue
            name = str(row.get("name") or "").strip()
            if not name:
                continue
            raw = row.get("value") if "value" in row else row.get("default")
            value = self._render(raw, scope)
            if row.get("type"):
                try:
                    value = _coerce_output_value(
                        value, str(row.get("type")), name,
                        row.get("children") if isinstance(row.get("children"), list) else None,
                    )
                except DagWorkflowExecutionError:
                    pass
            result[name] = value
        return result

    def _run_setvariable(self, config: dict[str, Any], scope: dict[str, Any]) -> dict[str, Any]:
        assignments = config.get("assignments") if isinstance(config.get("assignments"), list) else []
        if not assignments and config.get("name"):
            assignments = [{"name": config.get("name"), "value": config.get("value")}]
        result: dict[str, Any] = {}
        for row in assignments:
            if not isinstance(row, dict):
                continue
            name = str(row.get("name") or "").strip()
            if not name:
                continue
            value = self._render(row.get("value"), scope)
            if row.get("type"):
                value = _coerce_output_value(value, str(row.get("type")), name)
            result[name] = value
        return result

    def _run_intent(self, config: dict[str, Any], scope: dict[str, Any]) -> dict[str, Any]:
        local_inputs = self._render_param_rows(config.get("inputParameters"), scope)
        query: Any = next((item for item in local_inputs.values() if item not in (None, "")), None)
        if query is None:
            query = self._render(config.get("prompt") or "", scope)
        query_text = query if isinstance(query, str) else json.dumps(query, ensure_ascii=False, default=str)
        lowered = query_text.strip().lower()
        intents = config.get("intents") if isinstance(config.get("intents"), list) else []
        names: list[str] = []
        for item in intents:
            raw_name = item.get("name") if isinstance(item, dict) else item
            names.append(str(raw_name or "").strip())
        matched_index = -1
        matched_name = ""
        if lowered:
            for index, name in enumerate(names):
                if name and name.lower() in lowered:
                    matched_index, matched_name = index, name
                    break
            if matched_index < 0:
                for index, name in enumerate(names):
                    if name and lowered in name.lower():
                        matched_index, matched_name = index, name
                        break
        result: dict[str, Any] = {
            "classificationId": matched_index,
            "intent": matched_name,
            "name": matched_name,
        }
        output_schema = config.get("outputs") if isinstance(config.get("outputs"), list) else []
        for row in output_schema:
            if not isinstance(row, dict):
                continue
            row_name = str(row.get("name") or "").strip()
            if not row_name:
                continue
            if row_name == "classificationId":
                raw_value: Any = matched_index
            elif row_name in {"intent", "name", "className"}:
                raw_value = matched_name
            else:
                raw_value = _default_output_value(str(row.get("type") or ""))
            if row.get("type"):
                raw_value = _coerce_output_value(raw_value, str(row.get("type")), row_name)
            result[row_name] = raw_value
        return result

    def _run_parallel(self, config: dict[str, Any], scope: dict[str, Any]) -> dict[str, Any]:
        tasks_raw = config.get("tasks") if isinstance(config.get("tasks"), list) else []
        task_names: list[str] = []
        for item in tasks_raw:
            name = item.get("name") if isinstance(item, dict) else item
            if str(name or "").strip():
                task_names.append(str(name).strip())
        task_id = uuid4().hex
        tasks = [
            {"name": name, "taskId": uuid4().hex, "status": "created"}
            for name in task_names
        ]
        result: dict[str, Any] = {
            "taskId": task_id,
            "msg": "async task created",
            "success": True,
            "tasks": tasks,
            "outputs": [{"name": item["name"], "taskId": item["taskId"]} for item in tasks],
        }
        output_schema = config.get("outputs") if isinstance(config.get("outputs"), list) else []
        if output_schema:
            mapped: dict[str, Any] = {}
            for row in output_schema:
                if not isinstance(row, dict):
                    continue
                row_name = str(row.get("name") or "").strip()
                if not row_name:
                    continue
                if row_name in result:
                    mapped[row_name] = result[row_name]
                elif row_name == "output":
                    mapped[row_name] = result["tasks"]
                else:
                    mapped[row_name] = self._render(row.get("value"), scope) if row.get("value") else ""
            return mapped
        return result

    async def _run_code(
        self, node: dict[str, Any], scope: dict[str, Any], context: CapabilityExecutionContext,
    ) -> dict[str, Any]:
        config = node["config"]
        language = str(config.get("language") or "python").strip().lower()
        code = str(config.get("code") or "").strip()
        if not code:
            raise DagWorkflowExecutionError("code node requires code")
        if language not in {"python", "py", "python3"}:
            raise DagWorkflowExecutionError(
                f"code node language is not supported by the server runtime: {language}"
            )
        params = self._render_param_rows(config.get("inputParameters"), scope)
        source = (
            "from __future__ import annotations\n"
            "Args = dict\nOutput = dict\n"
            + code
            + "\n\n"
            + _CODE_NODE_WRAPPER
        )
        child_context = context.model_copy(update={"model_instance_id": context.model_instance_id})
        result = await self._internal.execute(
            "data.run_script@v1", {"code": source, "data": {"params": params}}, child_context,
        )
        if result.get("success") is False:
            raise DagWorkflowExecutionError(str(result.get("message") or "code node failed"))
        plugin_result = result.get("plugin_result")
        data = plugin_result.get("data") if isinstance(plugin_result, dict) else None
        if data is None:
            data = result.get("data")
        if data is None:
            data = result.get("result")
        if isinstance(data, dict) and isinstance(data.get("data"), dict) and len(data) == 1:
            data = data["data"]
        if data is None:
            data = {}
        if not isinstance(data, dict):
            data = {"output": data}
        output_schema = config.get("outputs") if isinstance(config.get("outputs"), list) else []
        if output_schema:
            output: dict[str, Any] = {}
            for row in output_schema:
                if not isinstance(row, dict):
                    continue
                row_name = str(row.get("name") or "").strip()
                if not row_name:
                    continue
                if row_name in data:
                    raw_value = data[row_name]
                elif len(output_schema) == 1:
                    raw_value = data
                else:
                    raw_value = _default_output_value(str(row.get("type") or ""))
                if row.get("type"):
                    raw_value = _coerce_output_value(
                        raw_value, str(row.get("type")), row_name,
                        row.get("children") if isinstance(row.get("children"), list) else None,
                    )
                output[row_name] = raw_value
            return output
        return data

    async def _run_llm(
        self, node: dict[str, Any], scope: dict[str, Any], context: CapabilityExecutionContext,
    ) -> dict[str, Any]:
        config = node["config"]
        if str(config.get("batchMode") or "single").strip().lower() == "batch":
            scopes = self._batch_run_scopes(config, scope)
            if len(scopes) > 1:
                results = [await self._run_llm_once(node, item_scope, context) for item_scope in scopes]
                return self._aggregate_batch_results(results)
            if scopes:
                return await self._run_llm_once(node, scopes[0], context)
        return await self._run_llm_once(node, scope, context)

    async def _run_llm_once(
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
        local_inputs = self._render_param_rows(config.get("inputParameters"), scope)
        vision_inputs = self._render_param_rows(config.get("visionInputs"), scope)
        batch = config.get("batch") if isinstance(config.get("batch"), dict) else {}
        batch_mode = str(config.get("batchMode") or "single").strip().lower() == "batch"
        batch_inputs = {} if batch_mode else self._render_param_rows(batch.get("inputLists"), scope)
        prompt_scope = {**scope, **batch_inputs, **vision_inputs, **local_inputs}
        prompt = str(self._render(config.get("prompt") or "", prompt_scope))
        system_prompt = str(self._render(config.get("systemPrompt") or "", prompt_scope))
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
        reasoning = _extract_reasoning_content(response)
        response_format = str(config.get("responseFormat") or ("json" if config.get("parseJson") else "text")).lower()
        if response_format not in {"text", "markdown", "json"}:
            response_format = "text"
        parse_json = bool(config.get("parseJson")) or response_format == "json"
        output_schema = config.get("outputs") if isinstance(config.get("outputs"), list) else []
        output_key = str(config.get("outputKey") or (output_schema[0].get("name") if output_schema else "text") or "text")
        result: dict[str, Any] = {}

        if parse_json:
            parsed: Any = content
            if isinstance(content, str):
                text_value = _strip_json_fence(content)
                try:
                    parsed = json.loads(text_value)
                except ValueError as exc:
                    if output_schema and any(
                        parse_param_type(row.get("type"))[0] in {"object", "array", "integer", "number", "boolean"}
                        for row in output_schema
                    ):
                        raise DagWorkflowExecutionError("llm output is not valid JSON") from exc
                    parsed = content
            if output_schema:
                if isinstance(parsed, dict):
                    for row in output_schema:
                        row_name = str(row.get("name") or "")
                        if not row_name:
                            continue
                        if row_name in parsed:
                            raw_value = parsed[row_name]
                        elif len(output_schema) == 1:
                            raw_value = parsed
                        else:
                            raw_value = _default_output_value(str(row.get("type") or ""))
                        result[row_name] = _coerce_output_value(
                            raw_value,
                            str(row.get("type") or ""),
                            row_name,
                            row.get("children") if isinstance(row.get("children"), list) else None,
                        )
                elif len(output_schema) == 1:
                    row = output_schema[0]
                    row_name = str(row.get("name") or output_key)
                    result[row_name] = _coerce_output_value(
                        parsed,
                        str(row.get("type") or ""),
                        row_name,
                        row.get("children") if isinstance(row.get("children"), list) else None,
                    )
                else:
                    result[output_key] = parsed
            else:
                result[output_key] = parsed
        else:
            text_value = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False, default=str)
            if output_schema:
                first = output_schema[0]
                first_name = str(first.get("name") or output_key)
                result[first_name] = _coerce_output_value(
                    text_value,
                    str(first.get("type") or "string"),
                    first_name,
                    first.get("children") if isinstance(first.get("children"), list) else None,
                )
                output_key = first_name
                for row in output_schema[1:]:
                    row_name = str(row.get("name") or "")
                    if not row_name:
                        continue
                    if row_name == "reasoning_content":
                        result[row_name] = reasoning
                    else:
                        result[row_name] = _default_output_value(str(row.get("type") or ""))
            else:
                result[output_key] = text_value

        if output_schema and any(str(row.get("name") or "") == "reasoning_content" for row in output_schema):
            result["reasoning_content"] = result.get("reasoning_content", reasoning)
        elif reasoning or (output_schema and (response_format in {"text", "markdown"} or any(_is_object_output_schema(row) for row in output_schema))):
            result.setdefault("reasoning_content", reasoning)
        return result

    async def _run_tool(
        self, node: dict[str, Any], scope: dict[str, Any], context: CapabilityExecutionContext,
        *, source: str = "model",
    ) -> dict[str, Any]:
        config = node["config"]
        if str(config.get("batchMode") or "single").strip().lower() == "batch":
            scopes = self._batch_run_scopes(config, scope)
            if len(scopes) > 1:
                results = [
                    await self._run_tool_once(node, item_scope, context, source=source)
                    for item_scope in scopes
                ]
                return self._aggregate_batch_results(results)
            if scopes:
                return await self._run_tool_once(node, scopes[0], context, source=source)
        return await self._run_tool_once(node, scope, context, source=source)

    async def _run_tool_once(
        self, node: dict[str, Any], scope: dict[str, Any], context: CapabilityExecutionContext,
        *, source: str = "model",
    ) -> dict[str, Any]:
        config = node["config"]
        capability_ref = str(config.get("capabilityRef") or "")
        arguments = self._render(config.get("arguments") or {}, scope)
        if not isinstance(arguments, dict):
            raise DagWorkflowExecutionError("tool arguments must resolve to an object")
        for row in config.get("inputParameters") or []:
            if not isinstance(row, dict):
                continue
            row_name = str(row.get("name") or "").strip()
            if row_name:
                arguments[row_name] = self._render(row.get("value"), scope)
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
        output = {"result": result}
        output_schema = config.get("outputs") if isinstance(config.get("outputs"), list) else []
        if output_schema:
            value_source = result.get("result") if isinstance(result.get("result"), dict) else result
            for row in output_schema:
                if not isinstance(row, dict):
                    continue
                row_name = str(row.get("name") or "").strip()
                if not row_name:
                    continue
                if isinstance(value_source, dict) and row_name in value_source:
                    output[row_name] = _coerce_output_value(
                        value_source[row_name],
                        str(row.get("type") or ""),
                        row_name,
                        row.get("children") if isinstance(row.get("children"), list) else None,
                    )
        return output

    def _batch_run_scopes(self, config: dict[str, Any], scope: dict[str, Any]) -> list[dict[str, Any]]:
        batch = config.get("batch") if isinstance(config.get("batch"), dict) else {}
        rows = batch.get("inputLists") if isinstance(batch.get("inputLists"), list) else []
        if not rows:
            return [scope]
        rendered: list[tuple[str, Any, bool]] = []
        max_length = 1
        has_list = False
        for row in rows:
            if not isinstance(row, dict):
                continue
            name = str(row.get("name") or "").strip()
            if not name:
                continue
            value = self._render(row.get("value"), scope)
            row_type = str(row.get("type") or "").strip().lower()
            if isinstance(value, str):
                text_value = value.strip()
                if text_value.startswith("[") or row_type.startswith("array"):
                    try:
                        parsed = json.loads(text_value)
                    except ValueError:
                        parsed = None
                    if isinstance(parsed, list):
                        value = parsed
            is_list = isinstance(value, list)
            if is_list:
                has_list = True
                max_length = max(max_length, len(value))
            rendered.append((name, value, is_list))
        if not rendered:
            return [scope]
        if not has_list:
            extra_values = {name: value for name, value, _ in rendered}
            return [{**scope, **extra_values}]
        max_runs = max(1, min(1000, self._int_value(batch.get("maxRuns"), 100)))
        count = min(max_length, max_runs)
        scopes: list[dict[str, Any]] = []
        for index in range(max(1, count)):
            extra_values: dict[str, Any] = {}
            for name, value, is_list in rendered:
                if is_list:
                    extra_values[name] = value[index] if index < len(value) else None
                else:
                    extra_values[name] = value
            scopes.append({**scope, **extra_values})
        return scopes

    def _aggregate_batch_results(self, results: list[dict[str, Any]]) -> dict[str, Any]:
        if not results:
            return {}
        if len(results) == 1:
            return results[0]
        aggregated: dict[str, Any] = {}
        keys: list[str] = []
        for result in results:
            if not isinstance(result, dict):
                continue
            for key in result:
                if key not in keys:
                    keys.append(key)
        for key in keys:
            aggregated[key] = [result.get(key) if isinstance(result, dict) else None for result in results]
        aggregated["results"] = results
        return aggregated

    async def _run_knowledge(
        self,
        node: dict[str, Any],
        scope: dict[str, Any],
        context: CapabilityExecutionContext,
        *,
        source: str = "model",
    ) -> dict[str, Any]:
        config = node["config"]
        kind = str(config.get("kind") or "").strip().lower()
        title = str(node.get("title") or "")
        if not kind:
            if "写入" in title or "write" in title.lower():
                kind = "write"
            elif "删除" in title or "delete" in title.lower():
                kind = "delete"
            else:
                kind = "search"
        if kind == "write":
            file_name = str(self._render(config.get("fileName") or "", scope))
            file_url = str(self._render(config.get("fileUrl") or config.get("url") or "", scope))
            document_id = str(self._render(config.get("documentId") or config.get("fileId") or "", scope))
            if not document_id:
                document_id = f"doc_{uuid4().hex[:12]}"
            datasets = config.get("datasets") if isinstance(config.get("datasets"), list) else []
            return {
                "documentId": document_id,
                "fileName": file_name,
                "fileUrl": file_url,
                "datasets": [str(item) for item in datasets],
                "isSuccess": True,
            }
        if kind == "delete":
            document_id = str(self._render(config.get("documentId") or "", scope))
            return {"documentId": document_id, "isSuccess": True}
        capability_ref = str(config.get("capabilityRef") or "knowledge.search@v1")
        if not capability_ref.startswith("knowledge."):
            capability_ref = "knowledge.search@v1"
        query = self._render(config.get("query") or "", scope)
        if not str(query).strip():
            local_inputs = self._render_param_rows(config.get("inputParameters"), scope)
            for value in local_inputs.values():
                if value not in (None, ""):
                    query = value
                    break
        arguments: dict[str, Any] = {"query": str(query)}
        top_k = config.get("topK")
        if top_k is None:
            top_k = config.get("top_n")
        if top_k is not None:
            arguments["top_n"] = max(1, min(20, self._int_value(top_k, 5)))
        if config.get("rerank") is not None:
            arguments["rerank"] = bool(config.get("rerank"))
        if source != "test" and self._employee_policy is not None:
            policy = await self._employee_policy.resolve(context.tenant_id, context.user_id)
            if not policy.allows_internal(capability_ref):
                raise DagWorkflowExecutionError("capability is not permitted for this employee")
        result = await self._internal.execute(capability_ref, arguments, context)
        if result.get("success") is False:
            raise DagWorkflowExecutionError(str(result.get("message") or "knowledge node failed"))
        raw_items = result.get("items")
        if not isinstance(raw_items, list):
            raw_items = result.get("usedChunks")
        if not isinstance(raw_items, list):
            raw_items = result.get("results")
        if not isinstance(raw_items, list):
            raw_items = []
        output_list: list[dict[str, Any]] = []
        for item in raw_items:
            if not isinstance(item, dict):
                item = {"output": str(item)}
            text_value = (
                item.get("output")
                if item.get("output") is not None
                else item.get("text") if item.get("text") is not None
                else item.get("content")
            )
            doc_id = (
                item.get("documentId")
                if item.get("documentId") is not None
                else item.get("document_id") if item.get("document_id") is not None
                else item.get("sourceId") or item.get("source_id") or ""
            )
            output_list.append({"output": str(text_value or ""), "documentId": str(doc_id or "")})
        return {
            "outputList": output_list,
            "total": len(output_list),
            "query": str(query),
            "result": result,
        }

    async def _run_http(self, config: dict[str, Any], scope: dict[str, Any]) -> dict[str, Any]:
        try:
            import httpx  # imported lazily so executor tests do not require network support
        except Exception as exc:  # pragma: no cover - dependency guard
            raise DagWorkflowExecutionError("http node requires httpx") from exc
        method = str(self._render(config.get("method") or "GET", scope)).strip().upper() or "GET"
        if method not in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}:
            method = "GET"
        url = str(self._render(config.get("url") or "", scope)).strip()
        if not url:
            raise DagWorkflowExecutionError("http node requires a url")
        params_raw = self._render(config.get("params") or {}, scope)
        headers_raw = self._render(config.get("headers") or {}, scope)
        params = params_raw if isinstance(params_raw, dict) else self._rows_to_object(params_raw)
        headers = headers_raw if isinstance(headers_raw, dict) else self._rows_to_object(headers_raw)
        auth_raw = config.get("auth") if isinstance(config.get("auth"), dict) else {}
        username = ""
        password = ""
        if auth_raw.get("authOpen"):
            auth_type = str(auth_raw.get("authType") or "BEARER_AUTH").strip().upper()
            if auth_type in {"BEARER_AUTH", "BEARER", "TOKEN"}:
                token = str(self._render(auth_raw.get("token") or "", scope)).strip()
                if token:
                    headers.setdefault("Authorization", f"Bearer {token}")
            elif auth_type in {"BASIC_AUTH", "BASIC"}:
                username = str(self._render(auth_raw.get("username") or "", scope))
                password = str(self._render(auth_raw.get("password") or "", scope))
            elif auth_type in {"CUSTOM", "API_KEY"}:
                key = str(self._render(auth_raw.get("key") or "", scope)).strip()
                value = str(self._render(auth_raw.get("value") or "", scope))
                if key:
                    headers[str(key)] = value
        body_type = str(config.get("bodyType") or "none").strip().lower()
        json_body: Any = None
        content: str | None = None
        data_body: dict[str, Any] | None = None
        if body_type == "json":
            rendered_body = self._render(config.get("body") or "", scope)
            if isinstance(rendered_body, (dict, list)):
                json_body = rendered_body
            elif rendered_body not in (None, ""):
                try:
                    json_body = json.loads(str(rendered_body))
                except ValueError:
                    content = str(rendered_body)
        elif body_type in {"raw-text", "raw", "text"}:
            content = str(self._render(config.get("body") or "", scope))
        elif body_type in {"form-data", "x-www-form-urlencoded", "form"}:
            rendered_form = self._render(config.get("bodyForm") or [], scope)
            data_body = (
                {str(k): v for k, v in rendered_form.items()}
                if isinstance(rendered_form, dict)
                else self._rows_to_object(rendered_form)
            )
        timeout = max(1.0, min(180.0, float(self._int_value(config.get("timeout"), 30) or 30)))
        retry_times = max(0, min(10, self._int_value(config.get("retryTimes"), 0)))
        attempts = 1 + retry_times
        response = None
        last_error: Exception | None = None
        auth_tuple = (username, password) if username or password else None
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True, trust_env=False) as client:
            for attempt in range(attempts):
                try:
                    request_kwargs: dict[str, Any] = {
                        "params": params or None,
                        "headers": headers or None,
                    }
                    if json_body is not None:
                        request_kwargs["json"] = json_body
                    if content is not None:
                        request_kwargs["content"] = content
                    if data_body is not None:
                        request_kwargs["data"] = data_body
                    if auth_tuple is not None:
                        request_kwargs["auth"] = auth_tuple
                    response = await client.request(method, url, **request_kwargs)
                    break
                except Exception as exc:  # noqa: BLE001 - retried below
                    last_error = exc
                    if attempt + 1 >= attempts:
                        raise DagWorkflowExecutionError(f"http request failed: {str(exc)[:500]}") from exc
        if response is None:
            raise DagWorkflowExecutionError(str(last_error or "http request failed"))
        body_text = response.text
        result: dict[str, Any] = {
            "body": body_text,
            "statusCode": response.status_code,
            "headers": dict(response.headers),
        }
        try:
            parsed_json = response.json()
        except ValueError:
            parsed_json = None
        if parsed_json is not None:
            result["json"] = parsed_json
        output_key = str(config.get("outputKey") or "").strip()
        if output_key:
            result[output_key] = body_text
        for row in config.get("outputs") or []:
            if not isinstance(row, dict):
                continue
            row_name = str(row.get("name") or "").strip()
            if not row_name or row_name in result:
                continue
            if row_name in {"body", "response", "data"}:
                result[row_name] = body_text
            elif row_name in {"statusCode", "status_code", "status"}:
                result[row_name] = response.status_code
            elif row_name in {"headers", "header"}:
                result[row_name] = dict(response.headers)
            elif isinstance(parsed_json, dict) and row_name in parsed_json:
                result[row_name] = parsed_json[row_name]
            elif row.get("type"):
                result[row_name] = _default_output_value(str(row.get("type") or ""))
        for row in config.get("outputs") or []:
            if not isinstance(row, dict):
                continue
            row_name = str(row.get("name") or "").strip()
            row_type = str(row.get("type") or "").strip()
            if not row_name or not row_type or row_name not in result:
                continue
            try:
                result[row_name] = _coerce_output_value(
                    result[row_name], row_type, row_name,
                    row.get("children") if isinstance(row.get("children"), list) else None,
                )
            except DagWorkflowExecutionError:
                pass
        return result

    @staticmethod
    def _rows_to_object(rows: Any) -> dict[str, Any]:
        result: dict[str, Any] = {}
        if isinstance(rows, dict):
            return {str(key): value for key, value in rows.items()}
        if isinstance(rows, list):
            for item in rows:
                if not isinstance(item, dict):
                    continue
                key = str(item.get("name") or item.get("key") or "").strip()
                if key:
                    result[key] = item.get("value")
        return result

    def _run_database(self, config: dict[str, Any], scope: dict[str, Any]) -> dict[str, Any]:
        operation = str(config.get("operation") or "insert").strip().lower()
        table = config.get("table") if isinstance(config.get("table"), dict) else {}
        table_id = str(
            table.get("id") or table.get("name") or table.get("tableName")
            or config.get("collection") or ""
        )
        rendered_table = self._render(table_id, scope)
        condition_rows_raw = config.get("conditionRows")
        if condition_rows_raw in (None, "", []):
            condition_rows_raw = config.get("filters") or []
        condition_rows = self._render(condition_rows_raw, scope)
        assignments = self._render_param_rows(config.get("assignments"), scope)
        if not assignments and isinstance(config.get("data"), dict):
            rendered_data = self._render(config.get("data"), scope)
            if isinstance(rendered_data, dict):
                assignments = {str(key): value for key, value in rendered_data.items()}
        rendered_sql = str(self._render(config.get("sql") or "", scope))
        limit = max(1, min(1000, self._int_value(config.get("limit"), 20)))
        order_by = str(self._render(config.get("orderBy") or "", scope))
        # No SQL connector is registered in the internal capability layer yet;
        # keep execution deterministic and expose structured diagnostics so
        # downstream nodes can reference the fields without failing the run.
        result: dict[str, Any] = {
            "operation": operation,
            "table": rendered_table,
            "outputList": [],
            "result": [],
            "rowNum": 0,
            "limit": limit,
        }
        if assignments:
            result["assignments"] = assignments
        if isinstance(condition_rows, list) or condition_rows:
            result["conditionRows"] = condition_rows
        if order_by:
            result["orderBy"] = order_by
        if rendered_sql:
            result["sql"] = rendered_sql
        for row in config.get("outputs") or []:
            if not isinstance(row, dict):
                continue
            row_name = str(row.get("name") or "").strip()
            if not row_name:
                continue
            if row_name in {"outputList", "rows", "result"}:
                result[row_name] = []
            elif row_name in {"rowNum", "row_num", "count"}:
                result[row_name] = 0
            elif row.get("type"):
                result.setdefault(row_name, _default_output_value(str(row.get("type") or "")))
        return result

    def _run_question(self, config: dict[str, Any], scope: dict[str, Any]) -> dict[str, Any]:
        question = str(self._render(config.get("question") or "", scope))
        local_inputs = self._render_param_rows(config.get("inputParameters"), scope)
        options = [str(self._render(item, scope)) for item in config.get("options") or []]
        result: dict[str, Any] = {
            "question": question,
            "options": options,
            "inputs": local_inputs,
            "USER_RESPONSE": "",
            "QUESTION_DATA": [{"content_type": "text", "content": question}] if question else [],
        }
        variable_name = str(config.get("variable") or "").strip()
        if variable_name:
            result.setdefault(variable_name, "")
        for row in config.get("outputs") or []:
            if not isinstance(row, dict):
                continue
            row_name = str(row.get("name") or "").strip()
            if not row_name:
                continue
            if row_name in result:
                if row.get("type"):
                    result[row_name] = _coerce_output_value(
                        result[row_name],
                        str(row.get("type") or ""),
                        row_name,
                        row.get("children") if isinstance(row.get("children"), list) else None,
                    )
                continue
            default_value = _default_output_value(str(row.get("type") or ""))
            result[row_name] = _coerce_output_value(
                default_value,
                str(row.get("type") or ""),
                row_name,
                row.get("children") if isinstance(row.get("children"), list) else None,
            )
        return result

    async def _run_subworkflow(
        self,
        node: dict[str, Any],
        scope: dict[str, Any],
        context: CapabilityExecutionContext,
        *,
        source: str = "model",
    ) -> dict[str, Any]:
        config = node["config"]
        if str(config.get("batchMode") or "single").strip().lower() == "batch":
            scopes = self._batch_run_scopes(config, scope)
            if len(scopes) > 1:
                results = [
                    await self._run_subworkflow_once(node, item_scope, context, source=source)
                    for item_scope in scopes
                ]
                return self._aggregate_batch_results(results)
            if scopes:
                return await self._run_subworkflow_once(node, scopes[0], context, source=source)
        return await self._run_subworkflow_once(node, scope, context, source=source)

    async def _run_subworkflow_once(
        self,
        node: dict[str, Any],
        scope: dict[str, Any],
        context: CapabilityExecutionContext,
        *,
        source: str = "model",
    ) -> dict[str, Any]:
        config = node["config"]
        workflow_ref = str(config.get("workflow") or "").strip()
        if not workflow_ref:
            raise DagWorkflowExecutionError("subworkflow node requires a workflow")
        target: dict[str, Any] | None = None
        getter = getattr(self._repository, "get_definition", None)
        if callable(getter):
            try:
                target = await getter(workflow_ref, context.tenant_id)
            except Exception:
                target = None
        if target is None:
            lister = getattr(self._repository, "list_definitions", None)
            if callable(lister):
                try:
                    rows = await lister(context.tenant_id, limit=500)
                except TypeError:
                    rows = await lister(context.tenant_id)
                except Exception:
                    rows = []
                for row in rows or []:
                    if not isinstance(row, dict):
                        continue
                    if workflow_ref in {
                        str(row.get("definition_id") or ""),
                        str(row.get("id") or ""),
                        str(row.get("slug") or ""),
                        str(row.get("name") or ""),
                    }:
                        target = row
                        break
        if target is None:
            raise DagWorkflowExecutionError(f"subworkflow not found: {workflow_ref}")
        definition_id = str(target.get("definition_id") or target.get("id") or workflow_ref)
        status = str(target.get("status") or "").strip().lower()
        if status and status != "published":
            raise DagWorkflowExecutionError("subworkflow is not published")
        arguments_raw = self._render(config.get("arguments") or {}, scope)
        arguments = arguments_raw if isinstance(arguments_raw, dict) else self._rows_to_object(arguments_raw)
        for row in config.get("inputParameters") or []:
            if not isinstance(row, dict):
                continue
            row_name = str(row.get("name") or "").strip()
            if row_name:
                arguments[row_name] = self._render(row.get("value"), scope)
        capability_ref = f"dagflow.{definition_id}@v1"
        if not await execution_is_allowed(
            main_id=context.tenant_id, user_id=context.user_id, capability=capability_ref,
        ):
            raise DagWorkflowExecutionError("capability is disabled by organization policy")
        result = await self._internal.execute(capability_ref, arguments, context)
        if result.get("success") is False:
            raise DagWorkflowExecutionError(str(result.get("message") or "subworkflow failed"))
        source_outputs = result.get("outputs") if isinstance(result.get("outputs"), dict) else None
        if source_outputs is None:
            source_outputs = result.get("result") if isinstance(result.get("result"), dict) else result
        output_schema = config.get("outputs") if isinstance(config.get("outputs"), list) else []
        if not output_schema:
            return dict(source_outputs) if isinstance(source_outputs, dict) else {"result": source_outputs}
        output: dict[str, Any] = {}
        for row in output_schema:
            if not isinstance(row, dict):
                continue
            row_name = str(row.get("name") or "").strip()
            if not row_name:
                continue
            raw_value = source_outputs.get(row_name) if isinstance(source_outputs, dict) and row_name in source_outputs else None
            if row.get("type"):
                raw_value = _coerce_output_value(
                    raw_value,
                    str(row.get("type") or ""),
                    row_name,
                    row.get("children") if isinstance(row.get("children"), list) else None,
                )
            output[row_name] = raw_value
        return output

    def _render_param_rows(self, rows: Any, scope: dict[str, Any]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        if not isinstance(rows, list):
            return result
        for row in rows:
            if not isinstance(row, dict):
                continue
            name = str(row.get("name") or "").strip()
            if name:
                result[name] = self._render(row.get("value"), scope)
        return result

    def _run_variable(self, config: dict[str, Any], scope: dict[str, Any]) -> dict[str, Any]:
        groups = config.get("groups") if isinstance(config.get("groups"), list) else []
        if not groups:
            return {"value": self._render(config.get("value"), scope)}
        rendered: list[tuple[str, Any]] = []
        result: dict[str, Any] = {}
        for group in groups:
            if not isinstance(group, dict):
                continue
            name = str(group.get("name") or "").strip()
            value = self._render(group.get("value"), scope)
            rendered.append((name, value))
            if name:
                result[name] = value
        strategy = str(config.get("strategy") or "first_non_empty")
        non_empty = [(name, value) for name, value in rendered if value not in (None, "", [], {})]
        if strategy == "first":
            chosen = rendered[0][1] if rendered else None
        elif strategy == "last":
            chosen = rendered[-1][1] if rendered else None
        elif strategy == "last_non_empty":
            chosen = non_empty[-1][1] if non_empty else None
        else:
            chosen = non_empty[0][1] if non_empty else None
        result["value"] = chosen
        result["output"] = chosen
        return result

    def _run_text(self, config: dict[str, Any], scope: dict[str, Any]) -> dict[str, Any]:
        local_inputs = self._render_param_rows(config.get("inputParameters"), scope)
        local_scope = {**scope, **local_inputs}
        method = str(config.get("method") or "concat")
        if method == "split":
            source = next(iter(local_inputs.values()), self._render(config.get("text") or "", local_scope))
            delimiter_value = self._render(config.get("delimiter"), local_scope)
            delimiter = str(delimiter_value) if delimiter_value is not None else ""
            text_value = source if isinstance(source, str) else json.dumps(source, ensure_ascii=False, default=str)
            output_value: Any = text_value.split(delimiter) if delimiter else [text_value]
        else:
            if "concatResult" in config:
                template = config.get("concatResult")
            else:
                template = config.get("text") if config.get("text") is not None else config.get("template")
            rendered = self._render(template, local_scope) if isinstance(template, str) and template else ""
            if rendered in (None, "") and local_inputs:
                separator = self._render(config.get("concatChar") or "", local_scope)
                separator = "" if separator is None else str(separator)
                rendered = separator.join(
                    item if isinstance(item, str) else json.dumps(item, ensure_ascii=False, default=str)
                    for item in local_inputs.values()
                )
            output_value = rendered
        output_schema = config.get("outputs") if isinstance(config.get("outputs"), list) else []
        first = output_schema[0] if output_schema and isinstance(output_schema[0], dict) else {}
        output_name = str(first.get("name") or "output")
        output_type = str(first.get("type") or ("array" if method == "split" else "string"))
        if method == "split" and output_type == "array":
            output_type = "array<string>"
        return {
            output_name: _coerce_output_value(
                output_value,
                output_type,
                output_name,
                first.get("children") if isinstance(first.get("children"), list) else None,
            )
        }

    def _run_json(self, config: dict[str, Any], scope: dict[str, Any]) -> dict[str, Any]:
        local_inputs = self._render_param_rows(config.get("inputParameters"), scope)
        value = next(iter(local_inputs.values()), self._render(config.get("input") or "", scope))
        mode = str(config.get("mode") or "stringify").lower()
        output_schema = config.get("outputs") if isinstance(config.get("outputs"), list) else []
        first = output_schema[0] if output_schema and isinstance(output_schema[0], dict) else {}
        output_name = str(first.get("name") or config.get("outputKey") or "output")
        if mode in {"parse", "deserialize", "object"}:
            if isinstance(value, str):
                try:
                    value = json.loads(_strip_json_fence(value))
                except ValueError as exc:
                    raise DagWorkflowExecutionError("json input is not valid JSON") from exc
            elif value is None:
                value = {}
            output_type = str(first.get("type") or ("array" if isinstance(value, list) else "object"))
            return {
                output_name: _coerce_output_value(
                    value,
                    output_type,
                    output_name,
                    first.get("children") if isinstance(first.get("children"), list) else None,
                )
            }
        serialized = json.dumps(value, ensure_ascii=False, default=str)
        output_type = str(first.get("type") or "string")
        return {output_name: _coerce_output_value(serialized, output_type, output_name)}

    def _evaluate_single_condition(self, config: dict[str, Any], scope: dict[str, Any]) -> bool:
        left = self._render(config.get("left"), scope)
        right = self._render(config.get("right"), scope)
        operator = str(config.get("operator") or "equals")
        if operator not in CONDITION_OPERATORS:
            operator = "equals"
        if operator == "equals":
            return left == right or str(left) == str(right)
        if operator == "not_equals":
            return not (left == right or str(left) == str(right))
        if operator == "contains":
            if isinstance(left, (list, tuple, set, dict)):
                return right in left
            return str(right) in str(left)
        if operator == "not_contains":
            return not self._evaluate_single_condition({"left": left, "operator": "contains", "right": right}, {})
        if operator == "is_empty":
            return left is None or left == "" or left == [] or left == {}
        if operator == "is_not_empty":
            return not self._evaluate_single_condition({"left": left, "operator": "is_empty", "right": ""}, {})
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

    def _evaluate_condition(self, config: dict[str, Any], scope: dict[str, Any]) -> bool:
        branches = config.get("branches")
        if isinstance(branches, list) and branches:
            for branch in branches:
                if not isinstance(branch, dict):
                    continue
                conditions = branch.get("conditions")
                if not isinstance(conditions, list) or not conditions:
                    continue
                results: list[bool] = []
                for condition in conditions:
                    if not isinstance(condition, dict):
                        continue
                    left_raw = str(condition.get("left") or "").strip()
                    right_raw = str(condition.get("right") or "").strip()
                    if not left_raw and not right_raw:
                        results.append(False)
                        continue
                    results.append(self._evaluate_single_condition(condition, scope))
                if not results:
                    continue
                logic = str(branch.get("logic") or "AND").upper()
                matched = any(results) if logic == "OR" else all(results)
                if matched:
                    return True
            return False
        return self._evaluate_single_condition(config, scope)

    def _render_outputs(self, config: dict[str, Any], scope: dict[str, Any]) -> dict[str, Any]:
        outputs: dict[str, Any] = {}
        for item in config.get("outputs") or []:
            value = self._render(item.get("value"), scope)
            if item.get("type"):
                value = _coerce_output_value(
                    value,
                    str(item.get("type")),
                    str(item.get("name") or "output"),
                    item.get("children") if isinstance(item.get("children"), list) else None,
                )
            outputs[item["name"]] = value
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
        normalized = str(path).replace("[", ".").replace("]", "")
        for part in normalized.split("."):
            if not part:
                continue
            if isinstance(current, dict) and part in current:
                current = current[part]
            elif isinstance(current, (list, tuple)) and part.isdigit():
                index = int(part)
                if 0 <= index < len(current):
                    current = current[index]
                else:
                    return _MISSING
            else:
                return _MISSING
        return current

    async def _publish(self, context: CapabilityExecutionContext, event: dict[str, Any]) -> None:
        try:
            await context.publish_progress(event)
        except Exception:
            return


_MISSING = object()
