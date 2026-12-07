from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

import pytest

from app.dsh_runtime.automation import workflow_service as workflow_module
from app.dsh_runtime.automation.subagent_service import DshSubagentService
from app.dsh_runtime.automation.workflow_service import (
    DshWorkflowService,
    WorkflowConflictError,
    WorkflowNotFoundError,
    WorkflowValidationError,
)
from app.dsh_runtime.errors import DshTransportError


class FakeSettings:
    DSH_WORKFLOW_MAX_SCRIPT_CHARS = 100_000
    DSH_WORKFLOW_MAX_ACTIVE_PER_TENANT = 2
    DSH_WORKFLOW_POLL_INTERVAL_SECONDS = 0.01
    DSH_WORKFLOW_MAX_RUNTIME_SECONDS = 5
    DSH_WORKFLOW_MAX_RESULT_CHARS = 262_144
    DSH_SUBAGENT_MAX_PROMPT_CHARS = 20_000


class FakeRepository:
    def __init__(self) -> None:
        self.definitions: dict[str, dict[str, Any]] = {}
        self.runs: dict[str, dict[str, Any]] = {}
        self.released: list[tuple[str, str]] = []

    async def list_definitions(self, main_id: str, *, keyword: str = "", limit: int = 100):
        return [row for row in self.definitions.values() if row["main_id"] == main_id][:limit]

    async def get_definition(self, definition_id: str, main_id: str):
        row = self.definitions.get(definition_id)
        return row if row and row["main_id"] == main_id else None

    async def create_definition(self, main_id: str, *, created_by: str, payload: dict[str, Any]):
        definition_id = f"wfd-{len(self.definitions) + 1}"
        now = datetime.utcnow()
        row = {
            "definition_id": definition_id, "main_id": main_id, "created_by": created_by,
            "created_at": now, "updated_at": now,
            **{key: payload.get(key) for key in (
                "name", "description", "when_to_use", "mode", "graph", "script", "graph_stale",
            )},
        }
        row["name"] = row.get("name") or ""
        row["description"] = row.get("description") or ""
        row["when_to_use"] = row.get("when_to_use") or ""
        row["mode"] = row.get("mode") or "visual"
        row["script"] = row.get("script") or ""
        row["graph_stale"] = bool(row.get("graph_stale"))
        self.definitions[definition_id] = row
        return row

    async def update_definition(self, definition_id: str, main_id: str, updates):
        row = self.definitions.get(definition_id)
        if row is None or row["main_id"] != main_id:
            return None
        row.update(updates)
        row["updated_at"] = datetime.utcnow()
        return row

    async def delete_definition(self, definition_id: str, main_id: str):
        row = self.definitions.pop(definition_id, None)
        return bool(row and row["main_id"] == main_id)

    async def create_run(self, document: dict[str, Any]):
        self.runs[document["run_id"]] = dict(document)
        return document

    async def get_run(self, run_id: str, main_id: str):
        row = self.runs.get(run_id)
        return row if row and row["main_id"] == main_id else None

    async def update_run(self, run_id: str, main_id: str, updates):
        row = self.runs.get(run_id)
        if row is not None and row["main_id"] == main_id:
            row.update(updates)
            row["updated_at"] = datetime.utcnow()

    async def list_runs(self, main_id: str, *, conversation_id=None, definition_id=None, limit=50):
        rows = [row for row in self.runs.values() if row["main_id"] == main_id]
        if conversation_id:
            rows = [row for row in rows if row["conversation_id"] == conversation_id]
        if definition_id:
            rows = [row for row in rows if row.get("definition_id") == definition_id]
        return rows[:limit]

    async def active_run_count(self, main_id: str):
        return sum(1 for row in self.runs.values()
                   if row["main_id"] == main_id and row["status"] in {"starting", "running"})

    async def recoverable_runs(self, *, limit: int = 50):
        return [row for row in self.runs.values() if row["status"] in {"starting", "running"}][:limit]


class FakeBindings:
    def __init__(self, binding: dict[str, Any] | None = None) -> None:
        self.binding = binding
        self.claimed: list[str] = []
        self.bound: list[tuple[str, str]] = []
        self.released: list[tuple[str, str]] = []

    async def current(self, conversation_id: str, *, tenant_id: str, user_id: str = ""):
        if self.binding is None:
            return None
        if self.binding.get("conversation_id") != conversation_id:
            return None
        if self.binding.get("tenant_id") != tenant_id:
            return None
        return dict(self.binding)

    async def claim_workflow(self, binding_id: str, claim_token: str):
        if self.binding is None or self.binding.get("binding_id") != binding_id:
            return None
        if self.binding.get("workflow_run_id"):
            return None
        self.binding["workflow_run_id"] = claim_token
        self.claimed.append(claim_token)
        return dict(self.binding)

    async def bind_workflow_run(self, binding_id: str, claim_token: str, run_id: str):
        if self.binding is None or self.binding.get("binding_id") != binding_id:
            return False
        if self.binding.get("workflow_run_id") != claim_token:
            return False
        self.binding["workflow_run_id"] = run_id
        self.bound.append((claim_token, run_id))
        return True

    async def release_workflow(self, binding_id: str, run_id: str):
        if self.binding is None or self.binding.get("binding_id") != binding_id:
            return False
        if self.binding.get("workflow_run_id") != run_id:
            return False
        self.binding["workflow_run_id"] = None
        self.released.append((binding_id, run_id))
        return True

    async def list_current_enterprise(self, tenant_id: str, *, limit: int = 500):
        return [dict(self.binding)] if self.binding and self.binding.get("tenant_id") == tenant_id else []

    async def list_current_workflow_claims(self):
        if self.binding and self.binding.get("workflow_run_id"):
            return [dict(self.binding)]
        return []


class FakeCoordinator:
    def __init__(self) -> None:
        self.restored: list[dict[str, Any]] = []

    async def restore(self, binding):
        self.restored.append(dict(binding))


class FakeGateway:
    def __init__(self) -> None:
        self.started: list[dict[str, Any]] = []
        self.cancelled: list[tuple[str, str, str]] = []
        self.prompts: list[tuple[str, str, str, str]] = []
        self.interrupts: list[tuple[str, str]] = []
        self.snapshot: dict[str, Any] = {"runId": "run-1", "status": "running", "events": []}
        self.start_error: Exception | None = None
        self.poll_error: Exception | None = None
        self.poll_calls = 0

    async def start_workflow(self, session_id, script, meta, args=None):
        if self.start_error is not None:
            raise self.start_error
        self.started.append({"session_id": session_id, "script": script, "meta": meta, "args": args})
        return {"run": dict(self.snapshot)}

    async def workflow_run(self, session_id, run_id):
        self.poll_calls += 1
        if self.poll_error is not None:
            raise self.poll_error
        return {"run": dict(self.snapshot)}

    async def cancel_workflow_run(self, session_id, run_id, reason=None):
        self.cancelled.append((session_id, run_id, reason or ""))
        return {"run": {**self.snapshot, "status": "cancelled"}}

    async def list_subagents(self, session_id):
        return {"subagents": [{"id": "child-1", "kind": "child"}], "diagnostics": [{"id": "bad", "kind": "diagnostic"}]}

    async def prompt_subagent(self, session_id, child_id, text, delivery="queue", request_id=None):
        self.prompts.append((session_id, child_id, text, delivery))
        return {"messageId": "message-1"}

    async def interrupt_subagent(self, session_id, child_id):
        self.interrupts.append((session_id, child_id))
        return {"accepted": True}


def binding(**overrides: Any) -> dict[str, Any]:
    value = {
        "binding_id": "binding-1",
        "conversation_id": "conversation-1",
        "kernel_session_id": "kernel-1",
        "runtime_id": "runtime-1",
        "tenant_id": "tenant-a",
        "preset_id": "askai-enterprise",
        "execution_location": "server",
        "active_turn": None,
        "workflow_run_id": None,
    }
    value.update(overrides)
    return value


class FakeDb:
    def __getitem__(self, name: str) -> object:
        return object()


def service(*, bindings=None, gateway=None, repository=None, coordinator=None) -> DshWorkflowService:
    value = DshWorkflowService(
        db=FakeDb(),
        bindings=bindings or FakeBindings(binding()),
        coordinator=coordinator or FakeCoordinator(),
        gateway=gateway or FakeGateway(),
        settings=FakeSettings(),
    )
    value._repository = repository or FakeRepository()
    return value  # type: ignore[attr-defined]


def test_definition_crud_validates_and_keeps_tenant_scope() -> None:
    async def run() -> None:
        svc = service()
        created = await svc.create_definition("tenant-a", created_by="admin", payload={
            "name": "  Audit  ", "description": "Check things", "mode": "script",
            "script": "return 1", "graph": None,
        })
        assert created["name"] == "Audit"
        assert created["mode"] == "script"
        assert created["id"] == "wfd-1"
        with pytest.raises(WorkflowValidationError):
            await svc.create_definition("tenant-a", created_by="admin", payload={"name": "  "})
        with pytest.raises(WorkflowNotFoundError):
            await svc.get_definition("wfd-1", "tenant-b")
        updated = await svc.update_definition("wfd-1", "tenant-a", {"name": "Audit v2"})
        assert updated["name"] == "Audit v2"
        await svc.delete_definition("wfd-1", "tenant-a")
        with pytest.raises(WorkflowNotFoundError):
            await svc.get_definition("wfd-1", "tenant-a")

    asyncio.run(run())


def test_start_run_claims_binds_and_persists_terminal_snapshot() -> None:
    async def run() -> None:
        repo = FakeRepository()
        bindings = FakeBindings(binding())
        gateway = FakeGateway()
        coordinator = FakeCoordinator()
        repo.definitions["wfd-1"] = {
            "definition_id": "wfd-1", "main_id": "tenant-a", "name": "Audit",
            "description": "", "when_to_use": "use me",
            "script": "return 1", "graph": {"stages": [
                {"title": "Inspect", "detail": "look"},
            ]},
        }
        svc = service(bindings=bindings, gateway=gateway, repository=repo, coordinator=coordinator)
        try:
            started = await svc.start_run(
                "tenant-a", conversation_id="conversation-1", created_by="admin",
                definition_id="wfd-1", args={"file": "a.txt"},
            )
            assert started["status"] == "running"
            assert gateway.started[0]["session_id"] == "kernel-1"
            assert gateway.started[0]["meta"]["description"] == "Audit"
            assert gateway.started[0]["meta"]["phases"] == [{"title": "Inspect", "detail": "look"}]
            assert bindings.claimed and bindings.bound
            assert coordinator.restored

            gateway.snapshot = {
                "runId": "run-1", "status": "completed",
                "result": {"ok": True}, "agentsStarted": 1,
                "events": [{"seq": 1, "type": "end", "time": 1, "data": {}}],
            }
            for _ in range(100):
                if repo.runs["run-1"]["status"] == "completed":
                    break
                await asyncio.sleep(0.01)
            row = repo.runs["run-1"]
            assert row["status"] == "completed"
            assert row["result"] == {"ok": True}
            assert (bindings.binding["binding_id"], "run-1") in bindings.released
        finally:
            await svc.close()

    asyncio.run(run())


def test_start_run_rejects_busy_or_ineligible_conversations() -> None:
    async def run() -> None:
        busy_turn = service(bindings=FakeBindings(binding(active_turn={"status": "running"})))
        with pytest.raises(WorkflowConflictError):
            await busy_turn.start_run("tenant-a", conversation_id="conversation-1",
                                      created_by="admin", script="return 1",
                                      meta={"name": "n", "description": "d"})

        busy_workflow = service(bindings=FakeBindings(binding(workflow_run_id="run-0")))
        with pytest.raises(WorkflowConflictError):
            await busy_workflow.start_run("tenant-a", conversation_id="conversation-1",
                                          created_by="admin", script="return 1",
                                          meta={"name": "n", "description": "d"})

        code = service(bindings=FakeBindings(binding(preset_id="code")))
        with pytest.raises(WorkflowValidationError):
            await code.start_run("tenant-a", conversation_id="conversation-1",
                                 created_by="admin", script="return 1",
                                 meta={"name": "n", "description": "d"})

        desktop = service(bindings=FakeBindings(binding(execution_location="desktop")))
        with pytest.raises(WorkflowValidationError):
            await desktop.start_run("tenant-a", conversation_id="conversation-1",
                                    created_by="admin", script="return 1",
                                    meta={"name": "n", "description": "d"})

        missing = service(bindings=FakeBindings(None))
        with pytest.raises(WorkflowNotFoundError):
            await missing.start_run("tenant-a", conversation_id="conversation-1",
                                    created_by="admin", script="return 1",
                                    meta={"name": "n", "description": "d"})

        limited_repo = FakeRepository()
        limited_repo.runs["run-a"] = {"run_id": "run-a", "main_id": "tenant-a", "status": "running", "conversation_id": "c-a"}
        limited_repo.runs["run-b"] = {"run_id": "run-b", "main_id": "tenant-a", "status": "running", "conversation_id": "c-b"}
        limited = service(bindings=FakeBindings(binding()), repository=limited_repo)
        with pytest.raises(WorkflowConflictError):
            await limited.start_run("tenant-a", conversation_id="conversation-1",
                                    created_by="admin", script="return 1",
                                    meta={"name": "n", "description": "d"})

    asyncio.run(run())


def test_start_run_releases_claim_when_host_start_fails() -> None:
    async def run() -> None:
        bindings = FakeBindings(binding())
        gateway = FakeGateway()
        gateway.start_error = DshTransportError("host down")
        svc = service(bindings=bindings, gateway=gateway)
        with pytest.raises(DshTransportError):
            await svc.start_run("tenant-a", conversation_id="conversation-1",
                                created_by="admin", script="return 1",
                                meta={"name": "n", "description": "d"})
        assert bindings.binding["workflow_run_id"] is None
        assert bindings.released

    asyncio.run(run())


def test_start_run_cancels_host_run_when_binding_lease_is_lost() -> None:
    async def run() -> None:
        bindings = FakeBindings(binding())
        gateway = FakeGateway()
        original_claim = bindings.claim_workflow

        async def claim_then_lose(binding_id: str, claim_token: str):
            await original_claim(binding_id, claim_token)
            bindings.binding["workflow_run_id"] = "someone-else"
            return dict(bindings.binding)

        bindings.claim_workflow = claim_then_lose  # type: ignore[method-assign]
        svc = service(bindings=bindings, gateway=gateway)
        with pytest.raises(WorkflowConflictError):
            await svc.start_run("tenant-a", conversation_id="conversation-1",
                                created_by="admin", script="return 1",
                                meta={"name": "n", "description": "d"})
        assert gateway.cancelled
        assert "binding_lease_lost" in gateway.cancelled[0][2]

    asyncio.run(run())


def test_watcher_marks_run_failed_after_transport_loss() -> None:
    async def run() -> None:
        repo = FakeRepository()
        bindings = FakeBindings(binding())
        gateway = FakeGateway()
        gateway.start_error = None
        svc = service(bindings=bindings, gateway=gateway, repository=repo)
        try:
            await svc.start_run("tenant-a", conversation_id="conversation-1",
                                created_by="admin", script="return 1",
                                meta={"name": "n", "description": "d"})
            gateway.poll_error = DshTransportError("host down")
            for _ in range(100):
                if repo.runs["run-1"]["status"] == "failed":
                    break
                await asyncio.sleep(0.01)
            assert repo.runs["run-1"]["error"] == "dsh_runtime_unavailable"
            assert bindings.released
        finally:
            await svc.close()

    asyncio.run(run())


def test_recover_running_reattaches_or_marks_interrupted() -> None:
    async def run() -> None:
        repo = FakeRepository()
        row = {
            "run_id": "run-1", "main_id": "tenant-a", "conversation_id": "conversation-1",
            "kernel_session_id": "kernel-1", "binding_id": "binding-1", "status": "running",
            "started_at": datetime.utcnow(),
        }
        repo.runs["run-1"] = dict(row)
        bindings = FakeBindings(binding(workflow_run_id="run-1"))
        gateway = FakeGateway()
        gateway.snapshot = {"runId": "run-1", "status": "completed", "result": 1,
                            "events": [], "agentsStarted": 0}
        svc = service(bindings=bindings, gateway=gateway, repository=repo)
        try:
            await svc.recover_running()
            assert repo.runs["run-1"]["status"] == "completed"
            assert bindings.released
        finally:
            await svc.close()

        repo2 = FakeRepository()
        repo2.runs["run-1"] = dict(row)
        bindings2 = FakeBindings(binding(workflow_run_id="other-run"))
        svc2 = service(bindings=bindings2, gateway=FakeGateway(), repository=repo2)
        try:
            await svc2.recover_running()
            assert repo2.runs["run-1"]["status"] == "interrupted"
            assert repo2.runs["run-1"]["error"] == "dsh_runtime_restarted"
            # The lease pointed at a run row that no longer exists; startup
            # recovery must clear it or the conversation stays busy forever.
            assert ("binding-1", "other-run") in bindings2.released
        finally:
            await svc2.close()

    asyncio.run(run())


def test_subagent_service_enforces_tenant_and_forwards_controls() -> None:
    async def run() -> None:
        bindings = FakeBindings(binding())
        coordinator = FakeCoordinator()
        gateway = FakeGateway()
        svc = DshSubagentService(
            bindings=bindings, coordinator=coordinator, gateway=gateway, settings=FakeSettings(),
        )
        listed = await svc.list("conversation-1", "tenant-a")
        assert listed["subagents"][0]["id"] == "child-1"
        assert listed["diagnostics"][0]["id"] == "bad"
        prompted = await svc.prompt(
            "conversation-1", "child-1", text="continue", delivery="queue", main_id="tenant-a",
        )
        assert prompted["messageId"] == "message-1"
        interrupted = await svc.interrupt("conversation-1", "child-1", main_id="tenant-a")
        assert interrupted["accepted"] is True
        assert gateway.prompts == [("kernel-1", "child-1", "continue", "queue")]
        assert gateway.interrupts == [("kernel-1", "child-1")]

        with pytest.raises(WorkflowNotFoundError):
            await svc.list("conversation-1", "tenant-b")
        with pytest.raises(WorkflowValidationError):
            await svc.prompt(
                "conversation-1", "child-1", text=" ", delivery="queue", main_id="tenant-a",
            )
        with pytest.raises(WorkflowValidationError):
            await svc.prompt(
                "conversation-1", "child-1", text="x", delivery="later", main_id="tenant-a",
            )

        desktop = DshSubagentService(
            bindings=FakeBindings(binding(execution_location="desktop")),
            coordinator=FakeCoordinator(), gateway=gateway, settings=FakeSettings(),
        )
        with pytest.raises(WorkflowValidationError):
            await desktop.list("conversation-1", "tenant-a")

    asyncio.run(run())


def test_watcher_times_out_and_cancels_the_host_run(monkeypatch) -> None:
    async def run() -> None:
        repo = FakeRepository()
        repo.runs["run-1"] = {
            "run_id": "run-1", "main_id": "tenant-a", "conversation_id": "conversation-1",
            "kernel_session_id": "kernel-1", "binding_id": "binding-1", "status": "running",
            "started_at": datetime.utcnow(),
        }
        bindings = FakeBindings(binding(workflow_run_id="run-1"))
        gateway = FakeGateway()
        svc = service(bindings=bindings, gateway=gateway, repository=repo)
        try:
            class FakeLoop:
                value = 0

                def time(self) -> float:
                    self.value += 100
                    return float(self.value)

            async def no_sleep(_seconds: float) -> None:
                return None

            monkeypatch.setattr(workflow_module.asyncio, "get_running_loop", lambda: FakeLoop())
            monkeypatch.setattr(workflow_module.asyncio, "sleep", no_sleep)
            await svc._watch("run-1", "tenant-a")
            assert gateway.cancelled
            assert "runtime limit" in gateway.cancelled[0][2]
            assert repo.runs["run-1"]["status"] == "failed"
            assert repo.runs["run-1"]["error"] == "workflow_runtime_limit_exceeded"
        finally:
            await svc.close()

    asyncio.run(run())
