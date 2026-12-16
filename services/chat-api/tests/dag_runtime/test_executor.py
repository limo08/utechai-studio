from __future__ import annotations

import asyncio

import pytest

from app.dag_runtime.executor import DagWorkflowExecutor
from app.dag_runtime.graph import normalize_graph
from app.enterprise_capabilities.runtime import CapabilityExecutionContext


class FakeRepository:
    def __init__(self):
        self.runs = {}
        self.node_results = []

    async def create_run(self, **kwargs):
        self.runs[kwargs["run_id"]] = dict(kwargs, status="running")
        return self.runs[kwargs["run_id"]]

    async def add_node_result(self, **kwargs):
        self.node_results.append(kwargs)

    async def finish_run(self, run_id, main_id, *, status, outputs=None, error=None, if_status=None):
        if if_status is not None and self.runs[run_id].get("status") != if_status:
            return False
        self.runs[run_id].update(status=status, outputs=outputs, error=error)
        return True


class FakeInternal:
    def __init__(self):
        self.calls = []

    async def execute(self, capability_ref, arguments, context):
        self.calls.append((capability_ref, arguments))
        return {"success": True, "echo": arguments.get("query")}


def _context() -> CapabilityExecutionContext:
    return CapabilityExecutionContext(
        tenant_id="tenant", user_id="user", conversation_id="c1",
        kernel_session_id="s1", profile_version="p1", action_id="a1",
        cancel_event=asyncio.Event(),
    )


def _branch_graph() -> dict:
    return normalize_graph({
        "nodes": [
            {"id": "start", "type": "start", "config": {"inputs": [
                {"name": "query", "type": "string", "required": True},
                {"name": "enabled", "type": "boolean", "required": False, "default": True},
            ]}},
            {"id": "tool_1", "type": "tool", "config": {
                "capabilityRef": "knowledge.search@v1",
                "arguments": {"query": "{{start.query}}"},
            }},
            {"id": "cond", "type": "condition", "config": {
                "left": "{{tool_1.result.echo}}", "operator": "contains", "right": "cat",
            }},
            {"id": "var", "type": "variable", "config": {"name": "verdict", "value": "matched"}},
            {"id": "end", "type": "end", "config": {"outputs": [
                {"name": "verdict", "value": "{{vars.verdict}}"},
                {"name": "echo", "value": "{{tool_1.result.echo}}"},
                {"name": "enabled", "value": "{{start.enabled}}"},
            ]}},
        ],
        "edges": [
            {"source": "start", "target": "tool_1"},
            {"source": "tool_1", "target": "cond"},
            {"source": "cond", "target": "var", "sourcePort": "true"},
            {"source": "var", "target": "end"},
            {"source": "cond", "target": "end", "sourcePort": "false"},
        ],
    })


def test_executes_tool_condition_and_variable_branch():
    repository = FakeRepository()
    internal = FakeInternal()
    executor = DagWorkflowExecutor(repository, internal)
    result = asyncio.run(executor.execute(
        definition={"definition_id": "d" * 32, "name": "Demo", "published_version": 1},
        graph=_branch_graph(),
        arguments={"query": "cat photos"},
        context=_context(),
    ))
    assert result["success"] is True
    assert result["outputs"] == {"verdict": "matched", "echo": "cat photos", "enabled": True}
    assert internal.calls == [("knowledge.search@v1", {"query": "cat photos"})]
    assert [row["status"] for row in repository.node_results] == ["completed", "completed", "completed", "completed"]
    assert repository.runs[result["runId"]]["status"] == "completed"


def test_false_branch_skips_variable():
    repository = FakeRepository()
    executor = DagWorkflowExecutor(repository, FakeInternal())
    result = asyncio.run(executor.execute(
        definition={"definition_id": "d" * 32, "name": "Demo", "published_version": 1},
        graph=_branch_graph(),
        arguments={"query": "dog photos"},
        context=_context(),
    ))
    assert result["outputs"]["verdict"] == ""
    assert result["outputs"]["echo"] == "dog photos"


def test_missing_required_input_fails_before_run():
    repository = FakeRepository()
    executor = DagWorkflowExecutor(repository, FakeInternal())
    with pytest.raises(Exception, match="missing required input"):
        asyncio.run(executor.execute(
            definition={"definition_id": "d" * 32, "name": "Demo", "published_version": 1},
            graph=_branch_graph(),
            arguments={},
            context=_context(),
        ))
    assert repository.runs == {}


def test_external_cancel_event_stops_run():
    repository = FakeRepository()
    executor = DagWorkflowExecutor(repository, FakeInternal())
    cancel = asyncio.Event()
    cancel.set()
    with pytest.raises(Exception):
        asyncio.run(executor.execute(
            definition={"definition_id": "d" * 32, "name": "Demo", "published_version": 1},
            graph=_branch_graph(),
            arguments={"query": "cat"},
            context=_context(),
            cancel_event=cancel,
        ))


class _DenyPolicy:
    async def resolve(self, tenant_id, user_id):
        return self

    def allows_internal(self, capability_ref):
        return False


def test_employee_policy_applies_to_model_runs_but_not_admin_test_runs():
    from app.dag_runtime.executor import DagWorkflowExecutionError

    for source in ("model", "test"):
        repository = FakeRepository()
        executor = DagWorkflowExecutor(repository, FakeInternal(), employee_policy=_DenyPolicy())
        if source == "model":
            with pytest.raises(DagWorkflowExecutionError):
                asyncio.run(executor.execute(
                    definition={"definition_id": "d", "name": "n", "published_version": 1},
                    graph=_branch_graph(), arguments={"query": "cat"},
                    context=_context(), source=source,
                ))
        else:
            result = asyncio.run(executor.execute(
                definition={"definition_id": "d", "name": "n", "published_version": 1},
                graph=_branch_graph(), arguments={"query": "cat"},
                context=_context(), source=source,
            ))
            assert result["outputs"]["echo"] == "cat"


def _loop_graph() -> dict:
    return {
        "nodes": [
            {"id": "start", "type": "start", "config": {"inputs": [
                {"name": "items", "type": "array", "default": [1, 2, 3, 4, 5]},
            ]}},
            {"id": "loop_1", "type": "loop", "config": {
                "loopType": "array", "items": "{{start.items}}",
                "outputs": [{"name": "output", "value": ""}],
            }},
            {"id": "setvar", "type": "setvariable", "config": {
                "parentId": "loop_1",
                "assignments": [{"name": "last", "value": "{{item}}", "type": "integer"}],
            }},
            {"id": "cond", "type": "condition", "config": {
                "parentId": "loop_1", "left": "{{item}}", "operator": "equals", "right": "4",
            }},
            {"id": "brk", "type": "break", "config": {"parentId": "loop_1"}},
            {"id": "end", "type": "end", "config": {"outputs": [
                {"name": "last", "value": "{{vars.last}}"},
                {"name": "loop_out", "value": "{{loop_1.output}}"},
            ]}},
        ],
        "edges": [
            {"source": "start", "target": "loop_1"},
            {"source": "loop_1", "target": "setvar"},
            {"source": "setvar", "target": "cond"},
            {"source": "cond", "target": "brk", "sourcePort": "true"},
            {"source": "loop_1", "target": "end"},
        ],
    }


def test_loop_runs_body_and_break_stops_iteration():
    repository = FakeRepository()
    executor = DagWorkflowExecutor(repository, FakeInternal())
    result = asyncio.run(executor.execute(
        definition={"definition_id": "d" * 32, "name": "Loop", "published_version": 1},
        graph=normalize_graph(_loop_graph()),
        arguments={},
        context=_context(),
    ))
    assert result["outputs"] == {"last": 4, "loop_out": [False, False, False, True]}
    assert sum(1 for row in repository.node_results if row["node_id"] == "setvar") == 4


def test_continue_skips_rest_of_iteration_and_intent_matches_keyword():
    graph = normalize_graph({
        "nodes": [
            {"id": "start", "type": "start", "config": {"inputs": [
                {"name": "q", "type": "string", "default": "我要退款"},
            ]}},
            {"id": "intent", "type": "intent", "config": {
                "inputParameters": [{"name": "query", "value": "{{start.q}}", "type": "string"}],
                "intents": [{"name": "售后问题"}, {"name": "退款"}],
                "outputs": [{"name": "classificationId", "type": "integer"}],
            }},
            {"id": "loop_1", "type": "loop", "config": {
                "loopType": "count", "loopCount": 4,
                "outputs": [{"name": "output", "value": ""}],
            }},
            {"id": "setvar", "type": "setvariable", "config": {
                "parentId": "loop_1",
                "assignments": [{"name": "last", "value": "{{index}}"}],
            }},
            {"id": "cond", "type": "condition", "config": {
                "parentId": "loop_1", "left": "{{index}}", "operator": "equals", "right": "2",
            }},
            {"id": "cont", "type": "continue", "config": {"parentId": "loop_1"}},
            {"id": "end", "type": "end", "config": {"outputs": [
                {"name": "cid", "value": "{{intent.classificationId}}"},
                {"name": "intent", "value": "{{intent.intent}}"},
                {"name": "last", "value": "{{vars.last}}"},
            ]}},
        ],
        "edges": [
            {"source": "start", "target": "intent"},
            {"source": "intent", "target": "loop_1"},
            {"source": "loop_1", "target": "setvar"},
            {"source": "setvar", "target": "cond"},
            {"source": "cond", "target": "cont", "sourcePort": "true"},
            {"source": "loop_1", "target": "end"},
        ],
    })
    executor = DagWorkflowExecutor(FakeRepository(), FakeInternal())
    result = asyncio.run(executor.execute(
        definition={"definition_id": "d" * 32, "name": "Loop", "published_version": 1},
        graph=graph,
        arguments={},
        context=_context(),
    ))
    assert result["outputs"] == {"cid": 1, "intent": "退款", "last": 3}
