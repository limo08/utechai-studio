from __future__ import annotations

import pytest

from app.dag_runtime.graph import (
    DagGraphError,
    graph_version,
    input_schema,
    normalize_graph,
    output_schema,
    slugify,
)


def _graph(**overrides):
    graph = {
        "version": 1,
        "nodes": [
            {"id": "start", "type": "start", "title": "Start", "config": {"inputs": [
                {"name": "query", "type": "string", "required": True, "description": "question"},
                {"name": "limit", "type": "integer", "required": False, "default": 3},
            ]}},
            {"id": "llm_1", "type": "llm", "title": "Answer", "config": {
                "prompt": "{{start.query}}", "outputKey": "text",
            }},
            {"id": "cond", "type": "condition", "title": "Check", "config": {
                "left": "{{llm_1.text}}", "operator": "contains", "right": "yes",
            }},
            {"id": "end", "type": "end", "title": "End", "config": {"outputs": [
                {"name": "result", "value": "{{llm_1.text}}"},
            ]}},
        ],
        "edges": [
            {"source": "start", "target": "llm_1"},
            {"source": "llm_1", "target": "cond"},
            {"source": "cond", "target": "end", "sourcePort": "true"},
            {"source": "cond", "target": "end", "sourcePort": "false"},
        ],
    }
    graph.update(overrides)
    return graph


def test_normalizes_and_builds_schemas():
    graph = normalize_graph(_graph())
    assert [node["id"] for node in graph["nodes"]] == ["start", "llm_1", "cond", "end"]
    assert graph["edges"][0]["sourcePort"] == "default"
    schema = input_schema(graph)
    assert schema["required"] == ["query"]
    assert schema["properties"]["limit"]["default"] == 3
    assert "result" in output_schema(graph)["properties"]


def test_rejects_cycle():
    graph = _graph()
    graph["edges"].append({"source": "end", "target": "llm_1"})
    with pytest.raises(DagGraphError, match="outgoing|cycle|end node"):
        normalize_graph(graph)


def test_rejects_unreachable_node():
    graph = _graph()
    graph["nodes"].append({"id": "orphan", "type": "variable", "config": {"name": "x", "value": "1"}})
    with pytest.raises(DagGraphError, match="unreachable"):
        normalize_graph(graph)


def test_condition_requires_port():
    graph = _graph()
    graph["edges"][2]["sourcePort"] = "default"
    with pytest.raises(DagGraphError, match="condition edges"):
        normalize_graph(graph)


def test_tool_node_cannot_call_another_workflow():
    graph = _graph()
    graph["nodes"].insert(1, {"id": "tool_1", "type": "tool", "config": {
        "capabilityRef": "dagflow.abc@v1", "arguments": {},
    }})
    graph["edges"].insert(1, {"source": "start", "target": "tool_1"})
    graph["edges"].insert(2, {"source": "tool_1", "target": "llm_1"})
    with pytest.raises(DagGraphError, match="cannot call other workflows"):
        normalize_graph(graph)


def test_tool_arguments_are_limited_to_json():
    graph = _graph()
    graph["nodes"].insert(1, {"id": "tool_1", "type": "tool", "config": {
        "capabilityRef": "knowledge.search@v1", "arguments": {"query": "{{start.query}}"},
    }})
    graph["edges"].insert(1, {"source": "start", "target": "tool_1"})
    graph["edges"].insert(2, {"source": "tool_1", "target": "llm_1"})
    assert normalize_graph(graph)["nodes"][1]["config"]["arguments"]["query"] == "{{start.query}}"


def test_version_is_stable_and_slug_is_safe():
    graph = normalize_graph(_graph())
    assert graph_version(graph, name="A", description="B") == graph_version(graph, name="A", description="B")
    assert graph_version(graph, name="A", description="B") != graph_version(graph, name="A", description="C")
    assert slugify("Customer Triage", "abcdef123") == "customer_triage_abcdef"
    assert slugify("客户分流", "abcdef123").startswith("flow_")
