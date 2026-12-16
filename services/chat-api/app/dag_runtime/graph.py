"""Validation and contract helpers for administrator-authored DAG workflows.

The graph is deliberately a small, closed vocabulary. It is an execution
contract, not JavaScript: every node's behaviour is implemented by the server,
so publishing a workflow can never smuggle arbitrary code into the runtime.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict, deque
from typing import Any

NODE_TYPES = frozenset({
    "start", "input", "end", "llm", "tool", "condition", "variable", "parallel",
    # Coze-aligned business-logic and tool catalogue.
    "knowledge", "subworkflow", "code", "intent", "loop", "batch", "break", "continue",
    "setvariable", "text", "json", "http", "database", "output", "question",
})
# Pass-through node types: accepted by the graph contract and rendered with a
# minimal, deterministic behaviour when no dedicated executor branch applies.
PASSTHROUGH_NODE_TYPES = frozenset({
    "input", "knowledge", "subworkflow", "code", "intent", "loop", "batch", "break", "continue",
    "setvariable", "text", "json", "http", "database", "output", "question",
})
# Nodes that terminate a control-flow branch and cannot have outgoing edges.
TERMINAL_NODE_TYPES = frozenset({"end", "break", "continue"})
INPUT_TYPES = frozenset({"string", "number", "integer", "boolean", "time", "file", "object", "array"})
CONDITION_OPERATORS = frozenset({
    "equals", "not_equals", "contains", "not_contains",
    "is_empty", "is_not_empty", "gt", "gte", "lt", "lte",
})
MAX_NODES = 100
MAX_EDGES = 200


class DagGraphError(ValueError):
    """The submitted graph cannot be executed faithfully."""


def _text(value: Any, *, limit: int = 4000) -> str:
    return str(value or "").strip()[:limit]


def _safe_identifier(value: Any, *, field: str) -> str:
    text = _text(value, limit=80)
    if not text or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", text):
        raise DagGraphError(f"{field} must be a stable identifier")
    return text


_GENERIC_TYPE_RE = re.compile(r"^(array|file)<([a-z_]+)>$")
_INPUT_TYPE_ALIASES = {"str": "string", "int": "integer", "num": "number", "bool": "boolean"}
_ELEMENT_TYPES = frozenset({"string", "integer", "number", "boolean", "time", "object", "array", "image", "video", "audio", "document", "other"})


def normalize_input_type(raw: Any) -> str:
    """Normalize an input parameter type while keeping Array<T>/File<T> detail."""
    value = _text(raw, limit=32).lower().replace(" ", "") or "string"
    value = _INPUT_TYPE_ALIASES.get(value, value)
    if value in INPUT_TYPES:
        return value
    generic = _GENERIC_TYPE_RE.fullmatch(value)
    if generic:
        base, element = generic.groups()
        if base == "file" and element in _ELEMENT_TYPES:
            return f"file<{element}>"
        if base == "array" and element in _ELEMENT_TYPES:
            return f"array<{element}>"
    raise DagGraphError(f"unsupported input type: {value}")


def input_type_schema(value_type: str) -> dict[str, Any]:
    """Convert an internal input type to a JSON-Schema compatible property."""
    generic = _GENERIC_TYPE_RE.fullmatch(value_type)
    if generic:
        base, element = generic.groups()
        if base == "array":
            return {"type": "array", "items": input_type_schema(element)}
        # File<T>: represented as a string URI/file descriptor to the model.
        return {"type": "string"}
    if value_type == "array":
        return {"type": "array"}
    if value_type == "time":
        return {"type": "string", "format": "date-time"}
    if value_type == "file":
        return {"type": "string"}
    if value_type in {"string", "integer", "number", "boolean", "object"}:
        return {"type": value_type}
    return {"type": "string"}


_TYPE_ALIASES = {
    "str": "string", "text": "string",
    "int": "integer", "long": "integer", "int64": "integer",
    "num": "number", "float": "number", "double": "number",
    "bool": "boolean",
    "datetime": "time", "date": "time",
    "obj": "object", "json": "object", "map": "object",
    "arr": "array", "list": "array",
}
_GENERIC_OUTPUT_RE = re.compile(r"^(array|file)<([a-z_]+)>$")


def parse_param_type(raw: Any) -> tuple[str, str | None]:
    """Return (base_type, element_type) for a persisted UI parameter type."""
    value = _text(raw, limit=32).lower().replace(" ", "")
    generic = _GENERIC_OUTPUT_RE.fullmatch(value)
    if generic:
        base, element = generic.groups()
        if element in _INPUT_TYPE_ALIASES:
            element = _INPUT_TYPE_ALIASES[element]
        return base, element
    if value in _INPUT_TYPE_ALIASES:
        value = _INPUT_TYPE_ALIASES[value]
    if value in _TYPE_ALIASES:
        value = _TYPE_ALIASES[value]
    if value == "{}":
        return "object", None
    if value == "array[]":
        return "array", "object"
    return value or "string", None


def normalize_param_type(raw: Any, *, allow_file: bool = True, strict: bool = False) -> str:
    """Canonicalise a page parameter type, optionally rejecting File outputs."""
    value = _text(raw, limit=32)
    if not value:
        return ""
    base, element = parse_param_type(value)
    if base == "file":
        if not allow_file:
            raise DagGraphError("file output type is not supported")
        if element:
            return f"file<{element}>"
        return "file"
    if base == "array":
        element = element or "object"
        if element in _TYPE_ALIASES:
            element = _TYPE_ALIASES[element]
        return f"array<{element}>"
    if base in INPUT_TYPES:
        return base
    if strict:
        raise DagGraphError(f"unsupported parameter type: {value}")
    return value


def _normalize_param_rows(rows: Any, *, allow_file: bool = True, limit: int = 80) -> list[dict[str, Any]]:
    if not isinstance(rows, list):
        return []
    result: list[dict[str, Any]] = []
    for item in rows[:limit]:
        if not isinstance(item, dict):
            continue
        row = dict(item)
        row["name"] = _text(item.get("name"), limit=120)
        if item.get("type") is not None:
            row["type"] = normalize_param_type(item.get("type"), allow_file=allow_file)
        if isinstance(item.get("children"), list):
            row["children"] = _normalize_param_rows(item["children"], allow_file=False, limit=limit)
        if "value" in row:
            row["value"] = _limited_json(row.get("value"))
        if "description" in row:
            row["description"] = _text(row.get("description"), limit=500)
        if "required" in row:
            row["required"] = bool(row.get("required"))
        result.append(row)
    return result


def _normalize_parameter_config(config: dict[str, Any]) -> dict[str, Any]:
    """Keep page-authored parameter rows/types in sync with the backend contract."""
    if not isinstance(config, dict):
        return config
    if isinstance(config.get("outputs"), list):
        config["outputs"] = _normalize_param_rows(config["outputs"], allow_file=False)
    for key in ("inputParameters", "variableParameters", "visionInputs", "assignments", "groups", "inputs"):
        if isinstance(config.get(key), list):
            config[key] = _normalize_param_rows(config[key], allow_file=True)
    batch = config.get("batch")
    if isinstance(batch, dict) and isinstance(batch.get("inputLists"), list):
        batch["inputLists"] = _normalize_param_rows(batch["inputLists"], allow_file=True)
    return config


def output_param_schema(row: dict[str, Any]) -> dict[str, Any]:
    """Build a nested JSON schema for one output parameter definition."""
    raw_type = str(row.get("type") or "").strip()
    children = row.get("children") if isinstance(row.get("children"), list) else []
    base, element = parse_param_type(raw_type) if raw_type else ("", None)
    if base == "array":
        schema: dict[str, Any] = {"type": "array"}
        if element == "object" and children:
            item_schema = output_param_schema({"type": "object", "children": children})
            schema["items"] = item_schema
        elif element:
            schema["items"] = output_param_schema({"type": element})
        else:
            schema["items"] = {"type": "object"}
    elif base == "object":
        if children:
            props: dict[str, Any] = {}
            required: list[str] = []
            for child in children:
                name = str(child.get("name") or "").strip()
                if not name:
                    continue
                props[name] = output_param_schema(child)
                if child.get("required"):
                    required.append(name)
            schema = {"type": "object", "properties": props}
            if required:
                schema["required"] = required
        else:
            schema = {"type": "object"}
    elif base == "time":
        schema = {"type": "string", "format": "date-time"}
    elif base in {"string", "integer", "number", "boolean"}:
        schema = {"type": base}
    elif base == "file":
        raise DagGraphError("file output type is not supported")
    else:
        schema = {"type": ["string", "number", "integer", "boolean", "object", "array", "null"]}
    if row.get("description"):
        schema["description"] = _text(row.get("description"), limit=500)
    return schema


def normalize_graph(raw: Any) -> dict[str, Any]:
    """Validate and canonicalise a graph document.

    Unknown keys are dropped so a stored snapshot is deterministic and can be
    content-hashed as the tool's version.
    """
    if not isinstance(raw, dict):
        raise DagGraphError("graph must be an object")
    nodes_raw = raw.get("nodes")
    edges_raw = raw.get("edges")
    if not isinstance(nodes_raw, list) or not nodes_raw:
        raise DagGraphError("graph.nodes must be a non-empty list")
    if len(nodes_raw) > MAX_NODES:
        raise DagGraphError(f"a workflow may contain at most {MAX_NODES} nodes")
    if not isinstance(edges_raw, list):
        raise DagGraphError("graph.edges must be a list")
    if len(edges_raw) > MAX_EDGES:
        raise DagGraphError(f"a workflow may contain at most {MAX_EDGES} edges")

    nodes: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in nodes_raw:
        if not isinstance(item, dict):
            raise DagGraphError("each node must be an object")
        node_id = _safe_identifier(item.get("id"), field="node.id")
        if node_id in seen:
            raise DagGraphError(f"duplicate node id: {node_id}")
        seen.add(node_id)
        node_type = _text(item.get("type"), limit=32)
        if node_type not in NODE_TYPES:
            raise DagGraphError(f"unsupported node type: {node_type}")
        config = item.get("config") if isinstance(item.get("config"), dict) else {}
        nodes.append({
            "id": node_id,
            "type": node_type,
            "title": _text(item.get("title"), limit=120) or node_type,
            "config": normalize_node_config(node_type, config),
        })

    node_by_id = {node["id"]: node for node in nodes}
    for node in nodes:
        parent_id = str(node["config"].get("parentId") or "")
        if not parent_id:
            continue
        parent = node_by_id.get(parent_id)
        if parent is None or parent["type"] not in {"loop", "batch"}:
            raise DagGraphError(f"node {node['id']} has an invalid loop/batch parentId: {parent_id}")
        if parent_id == node["id"]:
            raise DagGraphError(f"node {node['id']} cannot be its own parent")
    for node in nodes:
        if node["type"] in {"break", "continue"} and not node["config"].get("parentId"):
            raise DagGraphError(f"{node['type']} node must be inside a loop or batch body")
    for node in nodes:
        if node["type"] not in {"loop", "batch"}:
            continue
        raw_links = node["config"].get("bodyEndLinks")
        if not isinstance(raw_links, list):
            continue
        cleaned_links: list[dict[str, Any]] = []
        seen_links: set[tuple[str, str]] = set()
        for item in raw_links[:100]:
            if not isinstance(item, dict):
                continue
            source = _text(item.get("source"), limit=80)
            if not source or source not in node_by_id or source == node["id"]:
                continue
            # Only nodes nested inside this container can terminate at its end point.
            cursor = node_by_id.get(source)
            inside = False
            visited: set[str] = set()
            while cursor is not None and cursor["id"] not in visited:
                visited.add(cursor["id"])
                parent_id = str(cursor["config"].get("parentId") or "")
                if parent_id == node["id"]:
                    inside = True
                    break
                cursor = node_by_id.get(parent_id) if parent_id else None
            if not inside:
                continue
            source_port = _text(item.get("sourcePort"), limit=16) or "default"
            if node_by_id[source]["type"] == "condition":
                source_port = source_port if source_port in {"true", "false"} else "true"
            else:
                source_port = "default"
            key = (source, source_port)
            if key in seen_links:
                continue
            seen_links.add(key)
            cleaned_links.append({"source": source, "sourcePort": source_port})
        node["config"]["bodyEndLinks"] = cleaned_links
    starts = [node for node in nodes if node["type"] == "start"]
    ends = [node for node in nodes if node["type"] == "end"]
    if len(starts) != 1:
        raise DagGraphError("a workflow must have exactly one start node")
    if not ends:
        raise DagGraphError("a workflow must have at least one end node")

    edges: list[dict[str, Any]] = []
    edge_keys: set[tuple[str, str, str]] = set()
    for item in edges_raw:
        if not isinstance(item, dict):
            raise DagGraphError("each edge must be an object")
        source = _text(item.get("source"), limit=80)
        target = _text(item.get("target"), limit=80)
        if source not in node_by_id or target not in node_by_id:
            raise DagGraphError(f"edge references an unknown node: {source} -> {target}")
        source_port = _text(item.get("sourcePort"), limit=32) or "default"
        source_node = node_by_id[source]
        if source_node["type"] in TERMINAL_NODE_TYPES:
            raise DagGraphError("an end/break/continue node cannot have outgoing edges")
        if source_node["type"] == "condition" and source_port not in {"true", "false"}:
            raise DagGraphError("condition edges must use the true or false port")
        if source_node["type"] != "condition" and source_port not in {"default"}:
            raise DagGraphError("only condition nodes have true/false edges")
        key = (source, target, source_port)
        if key in edge_keys:
            continue
        edge_keys.add(key)
        edges.append({"source": source, "target": target, "sourcePort": source_port})

    _assert_acyclic(nodes, edges)
    _assert_reachable(node_by_id, starts[0]["id"], edges)
    return {"version": 1, "nodes": nodes, "edges": edges}


def normalize_node_config(node_type: str, config: dict[str, Any]) -> dict[str, Any]:
    normalized = _normalize_node_config(node_type, config)
    if isinstance(config, dict) and "description" in config:
        normalized["description"] = _text(config.get("description"), limit=500)
    if isinstance(config, dict) and config.get("parentId") is not None:
        # Keep loop/batch body membership for every node type, including the
        # ones with a dedicated config normalizer (condition, llm, tool...).
        parent_id = _text(config.get("parentId"), limit=80)
        if parent_id:
            normalized["parentId"] = parent_id
    return normalized


def _normalize_node_config(node_type: str, config: dict[str, Any]) -> dict[str, Any]:
    if node_type == "start":
        inputs = []
        seen: set[str] = set()
        for item in list(config.get("inputs") or [])[:40]:
            if not isinstance(item, dict):
                continue
            name = _safe_identifier(item.get("name"), field="input.name")
            if name in seen:
                raise DagGraphError(f"duplicate start input: {name}")
            seen.add(name)
            value_type = normalize_input_type(item.get("type"))
            inputs.append({
                "name": name,
                "type": value_type,
                "required": bool(item.get("required")),
                "description": _text(item.get("description"), limit=500),
                "default": item.get("default"),
            })
        return {"inputs": inputs}
    if node_type == "end":
        outputs = []
        seen: set[str] = set()
        for item in list(config.get("outputs") or [])[:40]:
            if not isinstance(item, dict):
                continue
            name = _safe_identifier(item.get("name"), field="output.name")
            if name in seen:
                raise DagGraphError(f"duplicate end output: {name}")
            seen.add(name)
            output_row: dict[str, Any] = {
                "name": name,
                "description": _text(item.get("description"), limit=500),
                "value": _text(item.get("value"), limit=20000),
            }
            if item.get("type"):
                output_row["type"] = normalize_param_type(item.get("type"), allow_file=False)
            if isinstance(item.get("children"), list):
                output_row["children"] = _normalize_param_rows(item["children"], allow_file=False)
            outputs.append(output_row)
        return {
            "outputs": outputs,
            "terminatePlan": _text(config.get("terminatePlan"), limit=32) or "returnVariables",
            "content": _text(config.get("content"), limit=20000),
            "streamingOutput": bool(config.get("streamingOutput")),
            "settingOnError": _limited_json(config.get("settingOnError") or {}),
        }
    if node_type == "input":
        inputs = []
        seen: set[str] = set()
        for item in list(config.get("inputs") or [])[:40]:
            if not isinstance(item, dict):
                continue
            name = _safe_identifier(item.get("name"), field="input.name")
            if name in seen:
                raise DagGraphError(f"duplicate input parameter: {name}")
            seen.add(name)
            value_type = normalize_input_type(item.get("type"))
            inputs.append({
                "name": name,
                "type": value_type,
                "required": bool(item.get("required")),
                "description": _text(item.get("description"), limit=500),
                "default": item.get("default"),
                "value": _limited_json(item.get("value")) if "value" in item else item.get("default"),
            })
        return {
            "inputs": inputs,
            "settingOnError": _limited_json(config.get("settingOnError") or {}),
        }
    if node_type == "output":
        outputs = []
        for item in list(config.get("outputs") or [])[:40]:
            if not isinstance(item, dict):
                continue
            name = _text(item.get("name"), limit=120)
            if not name:
                continue
            output_row: dict[str, Any] = {
                "name": name,
                "description": _text(item.get("description"), limit=500),
                "value": _text(item.get("value"), limit=20000),
            }
            if item.get("type"):
                output_row["type"] = normalize_param_type(item.get("type"), allow_file=False)
            if isinstance(item.get("children"), list):
                output_row["children"] = _normalize_param_rows(item["children"], allow_file=False)
            outputs.append(output_row)
        return {
            "outputs": outputs,
            "content": _text(config.get("content"), limit=20000),
            "streamingOutput": bool(config.get("streamingOutput")),
            "settingOnError": _limited_json(config.get("settingOnError") or {}),
        }
    if node_type == "llm":
        outputs = _normalize_param_rows(config.get("outputs") or [], allow_file=False)
        output_key = _text(config.get("outputKey"), limit=80)
        if not output_key and outputs:
            output_key = outputs[0].get("name") or ""
        output_key = _safe_identifier(output_key or "text", field="llm.outputKey")
        response_format = _text(config.get("responseFormat"), limit=16) or ("json" if config.get("parseJson") else "text")
        if response_format not in {"text", "markdown", "json"}:
            response_format = "text"
        return {
            "modelInstanceId": _text(config.get("modelInstanceId"), limit=128),
            "systemPrompt": _text(config.get("systemPrompt"), limit=20000),
            "prompt": _text(config.get("prompt"), limit=20000),
            "outputKey": output_key,
            "temperature": _bounded_number(config.get("temperature"), default=0.7, low=0.0, high=2.0),
            "maxTokens": int(_bounded_number(config.get("maxTokens"), default=2000, low=16, high=32000)),
            "parseJson": bool(config.get("parseJson")) or response_format == "json",
            "inputParameters": _normalize_param_rows(config.get("inputParameters") or [], allow_file=True),
            "outputs": outputs,
            "batchMode": _text(config.get("batchMode"), limit=16) or "single",
            "batch": _normalize_parameter_config({"batch": _limited_json(config.get("batch") or {})}).get("batch", {}),
            "skills": _limited_json(config.get("skills") or []),
            "visionInputs": _normalize_param_rows(config.get("visionInputs") or [], allow_file=True),
            "responseFormat": response_format,
            "supportContinuation": bool(config.get("supportContinuation")),
            "settingOnError": _limited_json(config.get("settingOnError") or {}),
        }
    if node_type == "tool":
        capability_ref = _text(config.get("capabilityRef"), limit=256)
        if not capability_ref:
            raise DagGraphError("tool node requires a capabilityRef")
        if capability_ref.startswith("dagflow."):
            raise DagGraphError("workflow tools cannot call other workflows")
        arguments = config.get("arguments")
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            raise DagGraphError("tool node arguments must be an object")
        return {
            "capabilityRef": capability_ref,
            "arguments": _limited_json(arguments),
            "batchMode": _text(config.get("batchMode"), limit=16) or "single",
            "batch": _normalize_parameter_config({"batch": _limited_json(config.get("batch") or {})}).get("batch", {}),
            "uiKind": _text(config.get("uiKind"), limit=64),
            "inputParameters": _normalize_param_rows(config.get("inputParameters") or [], allow_file=True),
            "outputs": _normalize_param_rows(config.get("outputs") or [], allow_file=False),
            "settingOnError": _limited_json(config.get("settingOnError") or {}),
        }
    if node_type == "condition":
        operator = _text(config.get("operator"), limit=32) or "equals"
        if operator not in CONDITION_OPERATORS:
            raise DagGraphError(f"unsupported condition operator: {operator}")
        return {
            "left": _text(config.get("left"), limit=20000),
            "operator": operator,
            "right": _text(config.get("right"), limit=20000),
            "branches": _limited_json(config.get("branches") or []),
            "outputs": _limited_json(config.get("outputs") or []),
            "settingOnError": _limited_json(config.get("settingOnError") or {}),
        }
    if node_type == "variable":
        groups = config.get("groups")
        has_groups = isinstance(groups, list) and len(groups) > 0
        name = _text(config.get("name"), limit=80)
        if not has_groups:
            name = _safe_identifier(name, field="variable.name")
        return {
            "name": name,
            "value": _text(config.get("value"), limit=20000),
            "mode": _text(config.get("mode"), limit=16) or "set",
            "strategy": _text(config.get("strategy"), limit=32) or "first_non_empty",
            "groups": _normalize_param_rows(groups or [], allow_file=True),
            "inputParameters": _normalize_param_rows(config.get("inputParameters") or [], allow_file=True),
            "outputs": _normalize_param_rows(config.get("outputs") or [], allow_file=False),
            "settingOnError": _limited_json(config.get("settingOnError") or {}),
        }
    if node_type == "parallel":
        return _generic_node_config(config)
    if node_type in PASSTHROUGH_NODE_TYPES:
        return _generic_node_config(config)
    raise DagGraphError(f"unsupported node type: {node_type}")


def _generic_node_config(config: dict[str, Any]) -> dict[str, Any]:
    """Keep an arbitrary but bounded JSON config for placeholder nodes."""
    try:
        encoded = json.dumps(config or {}, ensure_ascii=False, default=str)
    except (TypeError, ValueError) as exc:
        raise DagGraphError("node config must be JSON serialisable") from exc
    if len(encoded) > 20_000:
        raise DagGraphError("node config is too large")
    parsed = json.loads(encoded)
    if not isinstance(parsed, dict):
        return {}
    return _normalize_parameter_config(parsed)


def _bounded_number(value: Any, *, default: float, low: float, high: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = default
    return max(low, min(high, number))


def _limited_json(value: Any) -> Any:
    try:
        encoded = json.dumps(value, ensure_ascii=False, default=str)
    except (TypeError, ValueError) as exc:
        raise DagGraphError("node arguments must be JSON serialisable") from exc
    if len(encoded) > 100_000:
        raise DagGraphError("node arguments are too large")
    return json.loads(encoded)


def _assert_acyclic(nodes: list[dict[str, Any]], edges: list[dict[str, Any]]) -> None:
    indegree = {node["id"]: 0 for node in nodes}
    outgoing: dict[str, list[str]] = defaultdict(list)
    for edge in edges:
        indegree[edge["target"]] += 1
        outgoing[edge["source"]].append(edge["target"])
    queue = deque([node_id for node_id, degree in indegree.items() if degree == 0])
    visited = 0
    while queue:
        node_id = queue.popleft()
        visited += 1
        for target in outgoing.get(node_id, []):
            indegree[target] -= 1
            if indegree[target] == 0:
                queue.append(target)
    if visited != len(nodes):
        raise DagGraphError("workflow graph must not contain cycles")


def _assert_reachable(
    node_by_id: dict[str, dict[str, Any]],
    start_ids: list[str] | str,
    edges: list[dict[str, Any]],
) -> None:
    outgoing: dict[str, list[str]] = defaultdict(list)
    for edge in edges:
        outgoing[edge["source"]].append(edge["target"])
    starts = [start_ids] if isinstance(start_ids, str) else list(start_ids)
    seen = set(starts)
    queue = deque(starts)

    def drain() -> None:
        while queue:
            node_id = queue.popleft()
            for target in outgoing.get(node_id, []):
                if target not in seen:
                    seen.add(target)
                    queue.append(target)

    drain()
    # Nodes dragged into a reachable loop/batch body are part of that container
    # even before the user draws an explicit start wire inside the frame.
    changed = True
    while changed:
        changed = False
        for node_id, node in node_by_id.items():
            if node_id in seen:
                continue
            parent_id = str((node.get("config") or {}).get("parentId") or "")
            if parent_id and parent_id in seen:
                seen.add(node_id)
                queue.append(node_id)
                changed = True
        if changed:
            drain()
    unreachable = sorted(set(node_by_id) - seen)
    if unreachable:
        raise DagGraphError(f"unreachable nodes: {', '.join(unreachable)}")


def input_schema(graph: dict[str, Any]) -> dict[str, Any]:
    properties: dict[str, Any] = {}
    required: list[str] = []
    seen: set[str] = set()
    for node in graph["nodes"]:
        if node["type"] != "start":
            continue
        for item in node["config"].get("inputs") or []:
            name = item["name"]
            if name in seen:
                continue
            seen.add(name)
            prop: dict[str, Any] = dict(input_type_schema(item["type"]))
            if item.get("description"):
                prop["description"] = item["description"]
            if item.get("default") is not None:
                prop["default"] = item["default"]
            properties[name] = prop
            if item.get("required"):
                required.append(name)
    schema: dict[str, Any] = {
        "type": "object",
        "properties": properties,
        "additionalProperties": False,
    }
    if required:
        schema["required"] = required
    return schema


def output_schema(graph: dict[str, Any]) -> dict[str, Any]:
    properties: dict[str, Any] = {}
    required: list[str] = []
    for node in graph["nodes"]:
        if node["type"] != "end":
            continue
        for item in node["config"].get("outputs") or []:
            if item["name"] in properties:
                continue
            if item.get("type"):
                properties[item["name"]] = output_param_schema(item)
            else:
                properties[item["name"]] = {
                    "type": ["string", "number", "integer", "boolean", "object", "array", "null"],
                }
            required.append(item["name"])
    schema: dict[str, Any] = {"type": "object", "properties": properties}
    if required:
        schema["required"] = required
    return schema


def graph_version(graph: dict[str, Any], *, name: str = "", description: str = "") -> str:
    payload = json.dumps(
        {"graph": graph, "name": name, "description": description},
        ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    )
    return f"tool-{hashlib.sha256(payload.encode('utf-8')).hexdigest()[:24]}"


def slugify(name: str, seed: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "_", str(name or "").lower()).strip("_")
    if not base or not base[0].isalpha():
        base = f"flow_{base}".strip("_")
    if len(base) > 50:
        base = base[:50].rstrip("_")
    return f"{base or 'flow'}_{str(seed or '')[:6]}"
