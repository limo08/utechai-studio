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
    "start", "end", "llm", "tool", "condition", "variable", "parallel",
    # Coze-aligned catalogue. These execute as pass-through placeholders until
    # business-specific behaviour is implemented.
    "knowledge", "subworkflow", "code", "intent", "loop", "batch",
    "setvariable", "text", "json", "http", "database", "output", "question",
})
# Placeholder node types: accepted by the graph contract and rendered with a
# minimal, deterministic behaviour so drafts can be saved and tested.
PASSTHROUGH_NODE_TYPES = frozenset({
    "knowledge", "subworkflow", "code", "intent", "loop", "batch",
    "setvariable", "text", "json", "http", "database", "output", "question",
})
INPUT_TYPES = frozenset({"string", "number", "integer", "boolean", "object", "array"})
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
        if source_node["type"] == "end":
            raise DagGraphError("an end node cannot have outgoing edges")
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
            value_type = _text(item.get("type"), limit=16) or "string"
            if value_type not in INPUT_TYPES:
                raise DagGraphError(f"unsupported input type: {value_type}")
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
            outputs.append({
                "name": name,
                "value": _text(item.get("value"), limit=20000),
            })
        return {"outputs": outputs}
    if node_type == "llm":
        return {
            "modelInstanceId": _text(config.get("modelInstanceId"), limit=128),
            "systemPrompt": _text(config.get("systemPrompt"), limit=20000),
            "prompt": _text(config.get("prompt"), limit=20000),
            "outputKey": _safe_identifier(config.get("outputKey") or "text", field="llm.outputKey"),
            "temperature": _bounded_number(config.get("temperature"), default=0.7, low=0.0, high=2.0),
            "maxTokens": int(_bounded_number(config.get("maxTokens"), default=2000, low=16, high=32000)),
            "parseJson": bool(config.get("parseJson")),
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
        }
    if node_type == "condition":
        operator = _text(config.get("operator"), limit=32) or "equals"
        if operator not in CONDITION_OPERATORS:
            raise DagGraphError(f"unsupported condition operator: {operator}")
        return {
            "left": _text(config.get("left"), limit=20000),
            "operator": operator,
            "right": _text(config.get("right"), limit=20000),
        }
    if node_type == "variable":
        return {
            "name": _safe_identifier(config.get("name"), field="variable.name"),
            "value": _text(config.get("value"), limit=20000),
        }
    if node_type == "parallel":
        return {}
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
    return parsed if isinstance(parsed, dict) else {}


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


def _assert_reachable(node_by_id: dict[str, dict[str, Any]], start_id: str, edges: list[dict[str, Any]]) -> None:
    outgoing: dict[str, list[str]] = defaultdict(list)
    for edge in edges:
        outgoing[edge["source"]].append(edge["target"])
    seen = {start_id}
    queue = deque([start_id])
    while queue:
        node_id = queue.popleft()
        for target in outgoing.get(node_id, []):
            if target not in seen:
                seen.add(target)
                queue.append(target)
    unreachable = sorted(set(node_by_id) - seen)
    if unreachable:
        raise DagGraphError(f"unreachable nodes: {', '.join(unreachable)}")


def input_schema(graph: dict[str, Any]) -> dict[str, Any]:
    start = next(node for node in graph["nodes"] if node["type"] == "start")
    properties: dict[str, Any] = {}
    required: list[str] = []
    for item in start["config"].get("inputs") or []:
        prop: dict[str, Any] = {"type": item["type"]}
        if item.get("description"):
            prop["description"] = item["description"]
        if item.get("default") is not None:
            prop["default"] = item["default"]
        properties[item["name"]] = prop
        if item.get("required"):
            required.append(item["name"])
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
