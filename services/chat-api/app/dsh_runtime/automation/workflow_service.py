"""Administrator-facing DSH Workflow definitions, runs, and supervision."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime
from typing import Any
from bson import ObjectId

from app.core.config import get_settings
from app.dsh_runtime.bindings import KernelBindingRepository
from app.dsh_runtime.errors import DshNotFoundError, DshRuntimeError
from app.dsh_runtime.gateway import DshAgentKernelGateway
from app.dsh_runtime.runtime_coordinator import RuntimeCoordinator

from .repository import (
    TERMINAL_RUN_STATUSES,
    WorkflowAutomationRepository,
    definition_view,
    result_snapshot,
    run_view,
)


class WorkflowValidationError(RuntimeError):
    """The submitted definition or run request is not admissible."""


class WorkflowConflictError(RuntimeError):
    """The conversation or tenant is already busy with another operation."""


class WorkflowNotFoundError(DshNotFoundError):
    """The definition, run, or conversation binding does not exist."""


class DshWorkflowService:
    def __init__(
        self,
        *,
        db: Any,
        bindings: KernelBindingRepository,
        coordinator: RuntimeCoordinator,
        gateway: DshAgentKernelGateway,
        settings: Any | None = None,
    ) -> None:
        self._db = db
        self._bindings = bindings
        self._coordinator = coordinator
        self._gateway = gateway
        self._settings = settings
        self._repository = WorkflowAutomationRepository(db)
        self._watchers: dict[str, asyncio.Task[Any]] = {}

    def _config(self) -> Any:
        return self._settings or get_settings()

    async def ensure_indexes(self) -> None:
        await self._repository.ensure_indexes()

    async def close(self) -> None:
        tasks = list(self._watchers.values())
        self._watchers.clear()
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def list_conversations(
        self, main_id: str, *, keyword: str = "", limit: int = 100,
    ) -> list[dict[str, Any]]:
        bindings = await self._bindings.list_current_enterprise(main_id, limit=500)
        object_ids = []
        by_conversation: dict[str, dict[str, Any]] = {}
        for binding in bindings:
            conversation_id = str(binding.get("conversation_id") or "")
            if not ObjectId.is_valid(conversation_id):
                continue
            by_conversation[conversation_id] = binding
            object_ids.append(ObjectId(conversation_id))
        sessions: dict[str, dict[str, Any]] = {}
        if object_ids:
            cursor = self._db.chat_sessions.find({
                "_id": {"$in": object_ids},
                "main_id": main_id,
            })
            async for row in cursor:
                sessions[str(row["_id"])] = row
        needle = keyword.strip().casefold()
        items: list[dict[str, Any]] = []
        for conversation_id, binding in by_conversation.items():
            session = sessions.get(conversation_id)
            if session is None:
                continue
            title = str(session.get("title") or "")
            if needle and needle not in f"{title} {conversation_id}".casefold():
                continue
            active_turn = binding.get("active_turn")
            items.append({
                "conversationId": conversation_id,
                "title": title or conversation_id,
                "userId": str(binding.get("user_id") or ""),
                "updatedAt": str(session.get("updated_at") or binding.get("updated_at") or ""),
                "kernelSessionId": str(binding.get("kernel_session_id") or ""),
                "presetId": str(binding.get("preset_id") or ""),
                "executionLocation": str(binding.get("execution_location") or ""),
                "bindingStatus": str(binding.get("status") or ""),
                "activeTurn": str((active_turn or {}).get("status") or ""),
                "hasActiveWorkflow": bool(binding.get("workflow_run_id")),
            })
        items.sort(key=lambda item: item["updatedAt"], reverse=True)
        return items[: max(1, min(int(limit), 200))]

    async def list_definitions(
        self, main_id: str, *, keyword: str = "", limit: int = 100,
    ) -> list[dict[str, Any]]:
        rows = await self._repository.list_definitions(main_id, keyword=keyword, limit=limit)
        return [definition_view(row) for row in rows]

    async def get_definition(self, definition_id: str, main_id: str) -> dict[str, Any]:
        row = await self._repository.get_definition(definition_id, main_id)
        if row is None:
            raise WorkflowNotFoundError("workflow_definition_not_found")
        return definition_view(row)

    async def create_definition(
        self, main_id: str, *, created_by: str, payload: dict[str, Any],
    ) -> dict[str, Any]:
        normalized = self._validate_definition(payload)
        row = await self._repository.create_definition(
            main_id, created_by=created_by, payload=normalized,
        )
        return definition_view(row)

    async def update_definition(
        self, definition_id: str, main_id: str, payload: dict[str, Any],
    ) -> dict[str, Any]:
        await self.get_definition(definition_id, main_id)
        updates = self._validate_definition(payload, partial=True)
        if not updates:
            return await self.get_definition(definition_id, main_id)
        row = await self._repository.update_definition(definition_id, main_id, updates)
        if row is None:
            raise WorkflowNotFoundError("workflow_definition_not_found")
        return definition_view(row)

    async def delete_definition(self, definition_id: str, main_id: str) -> None:
        if not await self._repository.delete_definition(definition_id, main_id):
            raise WorkflowNotFoundError("workflow_definition_not_found")

    async def list_runs(
        self,
        main_id: str,
        *,
        conversation_id: str | None = None,
        definition_id: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        rows = await self._repository.list_runs(
            main_id, conversation_id=conversation_id,
            definition_id=definition_id, limit=limit,
        )
        return [run_view(row) for row in rows]

    async def get_run(self, run_id: str, main_id: str) -> dict[str, Any]:
        row = await self._repository.get_run(run_id, main_id)
        if row is None:
            raise WorkflowNotFoundError("workflow_run_not_found")
        return run_view(row)

    async def start_run(
        self,
        main_id: str,
        *,
        conversation_id: str,
        created_by: str,
        definition_id: str | None = None,
        script: str | None = None,
        meta: dict[str, Any] | None = None,
        args: Any | None = None,
    ) -> dict[str, Any]:
        settings = self._config()
        definition: dict[str, Any] | None = None
        if definition_id:
            definition = await self._repository.get_definition(definition_id, main_id)
            if definition is None:
                raise WorkflowNotFoundError("workflow_definition_not_found")
            script = str(definition.get("script") or "")
            meta = self._definition_meta(definition)
        if not isinstance(script, str) or not script.strip():
            raise WorkflowValidationError("workflow_script_required")
        max_script = int(settings.DSH_WORKFLOW_MAX_SCRIPT_CHARS)
        if len(script) > max_script:
            raise WorkflowValidationError("workflow_script_too_large")
        if not isinstance(meta, dict):
            raise WorkflowValidationError("workflow_meta_required")
        if args is not None:
            try:
                json.dumps(args, ensure_ascii=False)
            except (TypeError, ValueError) as exc:
                raise WorkflowValidationError("workflow_args_must_be_json") from exc

        binding = await self._require_binding(conversation_id, main_id)
        active_turn = binding.get("active_turn") or {}
        if active_turn.get("status") == "running":
            raise WorkflowConflictError("conversation_turn_running")
        if binding.get("workflow_run_id"):
            raise WorkflowConflictError("conversation_workflow_running")
        active = await self._repository.active_run_count(main_id)
        if active >= int(settings.DSH_WORKFLOW_MAX_ACTIVE_PER_TENANT):
            raise WorkflowConflictError("tenant_workflow_limit_reached")

        binding_id = str(binding["binding_id"])
        kernel_session_id = str(binding["kernel_session_id"])
        claim_token = f"wfa-{ObjectId()}"
        claimed = await self._bindings.claim_workflow(binding_id, claim_token)
        if claimed is None:
            raise WorkflowConflictError("conversation_busy")

        host_run: dict[str, Any] | None = None
        try:
            await self._coordinator.restore(binding)
            response = await self._gateway.start_workflow(
                kernel_session_id, script, meta, args,
            )
            host_run = self._host_run(response)
            run_id = str(host_run.get("runId") or "")
            if not run_id:
                raise WorkflowValidationError("dsh_runtime_returned_no_run_id")
            if not await self._bindings.bind_workflow_run(binding_id, claim_token, run_id):
                try:
                    await self._gateway.cancel_workflow_run(
                        kernel_session_id, run_id, "binding_lease_lost",
                    )
                finally:
                    raise WorkflowConflictError("conversation_binding_changed")
        except Exception:
            if host_run is not None and host_run.get("runId"):
                try:
                    await self._gateway.cancel_workflow_run(
                        kernel_session_id, str(host_run["runId"]), "workflow_start_failed",
                    )
                except DshRuntimeError:
                    pass
            await self._bindings.release_workflow(
                binding_id, str((host_run or {}).get("runId") or claim_token),
            )
            raise

        now = datetime.utcnow()
        document = {
            "run_id": run_id,
            "main_id": main_id,
            "definition_id": definition_id,
            "definition_name": str((definition or {}).get("name") or (meta or {}).get("name") or ""),
            "conversation_id": conversation_id,
            "kernel_session_id": kernel_session_id,
            "runtime_id": str(binding.get("runtime_id") or ""),
            "binding_id": binding_id,
            "script": script,
            "meta": meta,
            "args": args,
            "status": "running",
            "events": [],
            "result": None,
            "error": None,
            "agents_started": 0,
            "created_by": created_by,
            "started_at": now,
            "updated_at": now,
            "ended_at": None,
        }
        try:
            await self._repository.create_run(document)
        except Exception:
            # Without a run row no watcher can ever release the lease or cancel
            # the host run, so undo both before reporting the failure.
            try:
                await self._gateway.cancel_workflow_run(
                    kernel_session_id, run_id, "workflow_record_failed",
                )
            except DshRuntimeError:
                pass
            await self._bindings.release_workflow(binding_id, run_id)
            raise
        try:
            await self._persist_snapshot(main_id, run_id, host_run)
        except Exception:
            # The watcher owns terminal persistence and lease release; start it
            # before surfacing a transient snapshot write failure.
            self._ensure_watcher(run_id, main_id)
            raise
        row = await self._repository.get_run(run_id, main_id)
        if row is not None and str(row.get("status")) not in TERMINAL_RUN_STATUSES:
            self._ensure_watcher(run_id, main_id)
        return run_view(row or document)

    async def cancel_run(
        self, run_id: str, main_id: str, *, reason: str = "cancelled by administrator",
    ) -> dict[str, Any]:
        row = await self._repository.get_run(run_id, main_id)
        if row is None:
            raise WorkflowNotFoundError("workflow_run_not_found")
        if str(row.get("status")) in TERMINAL_RUN_STATUSES:
            return run_view(row)
        binding = await self._require_binding(str(row["conversation_id"]), main_id)
        if str(binding.get("kernel_session_id")) != str(row.get("kernel_session_id")):
            raise WorkflowConflictError("workflow_binding_changed")
        await self._coordinator.restore(binding)
        response = await self._gateway.cancel_workflow_run(
            str(row["kernel_session_id"]), run_id, reason,
        )
        await self._persist_snapshot(main_id, run_id, self._host_run(response))
        updated = await self._repository.get_run(run_id, main_id)
        if updated is not None and str(updated.get("status")) not in TERMINAL_RUN_STATUSES:
            self._ensure_watcher(run_id, main_id)
        return run_view(updated or row)

    async def recover_running(self) -> None:
        rows = await self._repository.recoverable_runs()
        for row in rows:
            run_id = str(row.get("run_id") or "")
            main_id = str(row.get("main_id") or "")
            if not run_id or not main_id:
                continue
            try:
                binding = await self._bindings.current(
                    str(row.get("conversation_id") or ""),
                    tenant_id=main_id, user_id="",
                )
                if (
                    binding is None
                    or str(binding.get("kernel_session_id")) != str(row.get("kernel_session_id"))
                    or str(binding.get("workflow_run_id")) != run_id
                ):
                    raise WorkflowConflictError("workflow_binding_changed")
                await self._coordinator.restore(binding)
                response = await self._gateway.workflow_run(
                    str(row["kernel_session_id"]), run_id,
                )
                await self._persist_snapshot(main_id, run_id, self._host_run(response))
                updated = await self._repository.get_run(run_id, main_id)
                if updated is not None and str(updated.get("status")) not in TERMINAL_RUN_STATUSES:
                    self._ensure_watcher(run_id, main_id)
            except Exception:
                await self._mark_failed(
                    main_id, run_id, "interrupted", "dsh_runtime_restarted",
                )
        await self._release_orphan_claims()

    async def _release_orphan_claims(self) -> None:
        """Release leases whose run row is missing or already terminal.

        A crash between claiming the binding and inserting the run document
        would otherwise leave the conversation permanently busy. Active runs
        (including ones beyond the recovery limit) are kept.
        """
        for binding in await self._bindings.list_current_workflow_claims():
            run_id = str(binding.get("workflow_run_id") or "")
            main_id = str(binding.get("tenant_id") or "")
            binding_id = str(binding.get("binding_id") or "")
            if not run_id or not main_id or not binding_id:
                continue
            row = await self._repository.get_run(run_id, main_id)
            if row is None or str(row.get("status")) in TERMINAL_RUN_STATUSES:
                await self._bindings.release_workflow(binding_id, run_id)

    async def _require_binding(self, conversation_id: str, main_id: str) -> dict[str, Any]:
        binding = await self._bindings.current(
            conversation_id, tenant_id=main_id, user_id="",
        )
        if binding is None:
            raise WorkflowNotFoundError("conversation_binding_not_found")
        if str(binding.get("preset_id") or "") == "code":
            raise WorkflowValidationError("code_preset_not_supported")
        if str(binding.get("execution_location") or "") not in {"server", "remote_sandbox"}:
            raise WorkflowValidationError("workflow_requires_server_execution")
        return binding

    def _validate_definition(
        self, payload: dict[str, Any], *, partial: bool = False,
    ) -> dict[str, Any]:
        settings = self._config()
        updates: dict[str, Any] = {}
        mapping = {
            "name": "name",
            "description": "description",
            "whenToUse": "when_to_use",
            "mode": "mode",
            "graph": "graph",
            "script": "script",
            "graphStale": "graph_stale",
        }
        for source, target in mapping.items():
            if source in payload and payload[source] is not None:
                updates[target] = payload[source]
        name = str(updates.get("name") or "").strip()
        if not partial or "name" in updates:
            if not name or len(name) > 120:
                raise WorkflowValidationError("workflow_name_invalid")
            updates["name"] = name
        if "description" in updates:
            updates["description"] = str(updates["description"] or "")[:2000]
        if "when_to_use" in updates:
            updates["when_to_use"] = str(updates["when_to_use"] or "")[:2000]
        if "mode" in updates and updates["mode"] not in {"visual", "script"}:
            raise WorkflowValidationError("workflow_mode_invalid")
        if "script" in updates:
            script = str(updates["script"] or "")
            if len(script) > int(settings.DSH_WORKFLOW_MAX_SCRIPT_CHARS):
                raise WorkflowValidationError("workflow_script_too_large")
            updates["script"] = script
        if "graph" in updates and updates["graph"] is not None and not isinstance(updates["graph"], dict):
            raise WorkflowValidationError("workflow_graph_invalid")
        if "graph_stale" in updates:
            updates["graph_stale"] = bool(updates["graph_stale"])
        if not partial:
            updates.setdefault("description", "")
            updates.setdefault("when_to_use", "")
            updates.setdefault("mode", "visual")
            updates.setdefault("script", "")
            updates.setdefault("graph", None)
            updates.setdefault("graph_stale", False)
        return updates

    @staticmethod
    def _definition_meta(definition: dict[str, Any]) -> dict[str, Any]:
        graph = definition.get("graph") or {}
        stages = graph.get("stages") if isinstance(graph, dict) else []
        phases: list[dict[str, str]] = []
        for stage in stages or []:
            if not isinstance(stage, dict):
                continue
            title = str(stage.get("title") or "").strip()
            if not title:
                continue
            phase = {"title": title}
            detail = str(stage.get("detail") or "").strip()
            if detail:
                phase["detail"] = detail
            phases.append(phase)
        name = str(definition.get("name") or "workflow")
        return {
            "name": name,
            "description": str(definition.get("description") or name),
            "whenToUse": str(definition.get("when_to_use") or ""),
            **({"phases": phases} if phases else {}),
        }

    @staticmethod
    def _host_run(response: dict[str, Any] | None) -> dict[str, Any]:
        if not isinstance(response, dict):
            raise WorkflowValidationError("dsh_runtime_invalid_workflow_response")
        run = response.get("run", response)
        if not isinstance(run, dict) or not run.get("runId"):
            raise WorkflowValidationError("dsh_runtime_invalid_workflow_response")
        return run

    async def _persist_snapshot(
        self, main_id: str, run_id: str, snapshot: dict[str, Any],
    ) -> None:
        settings = self._config()
        events = snapshot.get("events")
        if not isinstance(events, list):
            events = []
        status = str(snapshot.get("status") or "running")
        ended = status in TERMINAL_RUN_STATUSES
        updates: dict[str, Any] = {
            "status": status,
            "events": [event for event in events if isinstance(event, dict)][-500:],
            "result": result_snapshot(
                snapshot.get("result"), int(settings.DSH_WORKFLOW_MAX_RESULT_CHARS),
            ),
            "error": snapshot.get("error"),
            "agents_started": int(snapshot.get("agentsStarted") or 0),
        }
        if ended:
            updates["ended_at"] = datetime.utcnow()
        await self._repository.update_run(run_id, main_id, updates)
        if ended:
            row = await self._repository.get_run(run_id, main_id)
            if row is not None:
                await self._bindings.release_workflow(str(row.get("binding_id") or ""), run_id)

    def _ensure_watcher(self, run_id: str, main_id: str) -> None:
        existing = self._watchers.get(run_id)
        if existing is not None and not existing.done():
            return
        self._watchers[run_id] = asyncio.create_task(self._watch(run_id, main_id))

    async def _watch(self, run_id: str, main_id: str) -> None:
        settings = self._config()
        interval = max(0.2, float(settings.DSH_WORKFLOW_POLL_INTERVAL_SECONDS))
        max_runtime = max(5.0, float(settings.DSH_WORKFLOW_MAX_RUNTIME_SECONDS))
        loop = asyncio.get_running_loop()
        deadline = loop.time() + max_runtime
        grace_deadline: float | None = None
        misses = 0
        try:
            row = await self._repository.get_run(run_id, main_id)
            if row is None:
                return
            kernel_session_id = str(row.get("kernel_session_id") or "")
            while True:
                try:
                    response = await self._gateway.workflow_run(kernel_session_id, run_id)
                    misses = 0
                    snapshot = self._host_run(response)
                    await self._persist_snapshot(main_id, run_id, snapshot)
                    if str(snapshot.get("status")) in TERMINAL_RUN_STATUSES:
                        return
                except DshRuntimeError:
                    misses += 1
                    if misses >= 3:
                        await self._mark_failed(
                            main_id, run_id, "failed", "dsh_runtime_unavailable",
                        )
                        return
                now = loop.time()
                if grace_deadline is None and now >= deadline:
                    try:
                        await self._gateway.cancel_workflow_run(
                            kernel_session_id, run_id, "workflow runtime limit exceeded",
                        )
                    except DshRuntimeError:
                        pass
                    grace_deadline = now + 5.0
                elif grace_deadline is not None and now >= grace_deadline:
                    await self._mark_failed(
                        main_id, run_id, "failed", "workflow_runtime_limit_exceeded",
                    )
                    return
                await asyncio.sleep(interval)
        except asyncio.CancelledError:
            raise
        except Exception:
            await self._mark_failed(main_id, run_id, "failed", "workflow_watch_failed")
        finally:
            self._watchers.pop(run_id, None)

    async def _mark_failed(
        self, main_id: str, run_id: str, status: str, error: str,
    ) -> None:
        row = await self._repository.get_run(run_id, main_id)
        if row is None:
            return
        await self._repository.update_run(run_id, main_id, {
            "status": status,
            "error": error,
            "ended_at": datetime.utcnow(),
        })
        await self._bindings.release_workflow(str(row.get("binding_id") or ""), run_id)
