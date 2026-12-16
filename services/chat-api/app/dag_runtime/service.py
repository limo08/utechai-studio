"""Lifecycle and execution service for isolated DAG workflows."""

from __future__ import annotations

import asyncio
import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

from app.core.config import get_settings
from app.enterprise_capabilities.runtime import (
    CapabilityExecutionContext,
    InternalCapabilityService,
)
from app.enterprise_capabilities.runtime.timeouts import MAX_CAPABILITY_EXECUTION_MS

from .executor import DagWorkflowExecutor
from .graph import (
    DagGraphError,
    graph_version,
    input_schema,
    normalize_graph,
    output_schema,
    slugify,
)
from .repository import (
    DagWorkflowRepository,
    definition_view,
    node_run_view,
    run_view,
    share_view,
    version_view,
)

_CAPABILITY_REF = re.compile(r"^dagflow\.([0-9a-f]{32})@v1$")


class DagWorkflowNotFoundError(LookupError):
    pass


class DagWorkflowValidationError(ValueError):
    pass


class DagWorkflowConflictError(RuntimeError):
    pass


def _default_graph() -> dict[str, Any]:
    return {
        "version": 1,
        "nodes": [
            {
                "id": "start",
                "type": "start",
                "title": "开始",
                "config": {"inputs": [{
                    "name": "input",
                    "type": "string",
                    "required": False,
                    "description": "用户传入的内容",
                    "default": "",
                }]},
            },
            {
                "id": "end",
                "type": "end",
                "title": "结束",
                "config": {"outputs": [{"name": "result", "value": "{{start.input}}"}]},
            },
        ],
        "edges": [{"source": "start", "target": "end", "sourcePort": "default"}],
    }


def _text(value: Any, *, limit: int) -> str:
    return str(value or "").strip()[:limit]


class DagWorkflowService:
    def __init__(
        self,
        *,
        db: Any,
        internal_capabilities: InternalCapabilityService,
        settings: Any | None = None,
        employee_policy: Any = None,
    ) -> None:
        self._db = db
        self._settings = settings
        self._repository = DagWorkflowRepository(db)
        self._executor = DagWorkflowExecutor(self._repository, internal_capabilities, employee_policy)
        self._run_cancels: dict[str, asyncio.Event] = {}

    @property
    def repository(self) -> DagWorkflowRepository:
        return self._repository

    def _config(self) -> Any:
        return self._settings or get_settings()

    def _timeout_ms(self, value: Any) -> int:
        default = int(getattr(self._config(), "DAG_WORKFLOW_DEFAULT_RUNTIME_SECONDS", 300)) * 1000
        maximum = min(
            int(getattr(self._config(), "DAG_WORKFLOW_MAX_RUNTIME_SECONDS", 1800)) * 1000,
            # The published tool profile enforces this ceiling; exceeding it
            # would make profile compilation fail for the entire tenant.
            MAX_CAPABILITY_EXECUTION_MS,
        )
        try:
            number = int(value)
        except (TypeError, ValueError):
            number = default
        return max(1000, min(maximum, number))

    async def ensure_indexes(self) -> None:
        await self._repository.ensure_indexes()

    async def list_definitions(
        self, main_id: str, *, keyword: str = "", limit: int = 100,
    ) -> list[dict[str, Any]]:
        rows = await self._repository.list_definitions(main_id, keyword=keyword, limit=limit)
        return [definition_view(row) for row in rows]

    async def get_definition(self, definition_id: str, main_id: str) -> dict[str, Any]:
        row = await self._repository.get_definition(definition_id, main_id)
        if row is None:
            raise DagWorkflowNotFoundError("workflow not found")
        return definition_view(row)

    async def list_versions(self, definition_id: str, main_id: str) -> list[dict[str, Any]]:
        await self.get_definition(definition_id, main_id)
        rows = await self._repository.list_versions(definition_id, main_id)
        return [version_view(row) for row in rows]

    @staticmethod
    def _share_token_hash(token: str) -> str:
        return hashlib.sha256(str(token or "").encode("utf-8")).hexdigest()

    async def create_share(
        self,
        definition_id: str,
        main_id: str,
        *,
        created_by: str = "admin",
        expires_in_days: int | None = 30,
    ) -> dict[str, Any]:
        row = await self._repository.get_definition(definition_id, main_id)
        if row is None:
            raise DagWorkflowNotFoundError("workflow not found")
        view = definition_view(row)
        graph = self._normalize(view.get("editorGraph") or row.get("graph") or _default_graph())
        snapshot = {
            "name": view["name"],
            "description": view["description"],
            "whenToUse": view["whenToUse"],
            "status": view["status"],
            "version": view["version"],
            "graph": graph,
            "inputSchema": input_schema(graph),
            "outputSchema": output_schema(graph),
            "timeoutMs": view["timeoutMs"],
            "publishedAt": view["publishedAt"],
            "updatedAt": view["updatedAt"],
        }
        try:
            days = 30 if expires_in_days is None else int(expires_in_days)
        except (TypeError, ValueError):
            days = 30
        days = max(1, min(365, days))
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(days=days)
        token = secrets.token_urlsafe(32)
        share_id = uuid4().hex
        doc = await self._repository.create_share(
            main_id=main_id,
            share_id=share_id,
            definition_id=definition_id,
            token_hash=self._share_token_hash(token),
            snapshot=snapshot,
            created_by=created_by,
            expires_at=expires_at,
        )
        return {
            **share_view(doc),
            "token": token,
        }

    async def list_shares(self, definition_id: str, main_id: str) -> list[dict[str, Any]]:
        row = await self._repository.get_definition(definition_id, main_id)
        if row is None:
            raise DagWorkflowNotFoundError("workflow not found")
        rows = await self._repository.list_shares(definition_id, main_id)
        return [share_view(item) for item in rows]

    async def get_shared_workflow(self, token: str, main_id: str) -> dict[str, Any]:
        clean = str(token or "").strip()
        if not clean:
            raise DagWorkflowNotFoundError("share link is unavailable")
        row = await self._repository.get_share_by_token_hash(
            main_id, self._share_token_hash(clean),
        )
        if row is None or row.get("status") != "active":
            raise DagWorkflowNotFoundError("share link is unavailable")
        expires_at = row.get("expires_at")
        if isinstance(expires_at, datetime):
            now = datetime.now(timezone.utc)
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            if now >= expires_at:
                raise DagWorkflowNotFoundError("share link has expired")
        await self._repository.mark_share_viewed(str(row.get("_id") or ""), main_id)
        snapshot = dict(row.get("snapshot") or {})
        return {
            "shareId": row.get("_id"),
            "definitionId": row.get("definition_id"),
            "name": snapshot.get("name") or "",
            "description": snapshot.get("description") or "",
            "whenToUse": snapshot.get("whenToUse") or "",
            "status": snapshot.get("status") or "draft",
            "version": int(snapshot.get("version") or 0),
            "graph": snapshot.get("graph") or _default_graph(),
            "inputSchema": snapshot.get("inputSchema") or {},
            "outputSchema": snapshot.get("outputSchema") or {},
            "timeoutMs": int(snapshot.get("timeoutMs") or 300_000),
            "publishedAt": snapshot.get("publishedAt"),
            "updatedAt": snapshot.get("updatedAt"),
            "createdBy": row.get("created_by") or "",
            "createdAt": share_view(row).get("createdAt"),
            "expiresAt": share_view(row).get("expiresAt"),
        }

    async def revoke_share(
        self, definition_id: str, share_id: str, main_id: str,
    ) -> dict[str, Any]:
        row = await self._repository.revoke_share(share_id, definition_id, main_id)
        if row is None:
            raise DagWorkflowNotFoundError("share link not found")
        return {"shareId": share_id, "revoked": True}

    async def create_definition(
        self,
        main_id: str,
        *,
        name: str,
        description: str = "",
        when_to_use: str = "",
        graph: dict[str, Any] | None = None,
        timeout_ms: Any = None,
        created_by: str = "",
    ) -> dict[str, Any]:
        clean_name = _text(name, limit=120)
        if not clean_name:
            raise DagWorkflowValidationError("name is required")
        normalized = self._normalize(graph if graph is not None else _default_graph())
        definition_id = uuid4().hex
        slug = await self._unique_slug(main_id, slugify(clean_name, definition_id))
        row = await self._repository.create_definition(
            main_id=main_id,
            definition_id=definition_id,
            slug=slug,
            name=clean_name,
            description=_text(description, limit=4000),
            when_to_use=_text(when_to_use, limit=4000),
            graph=normalized,
            input_schema=input_schema(normalized),
            output_schema=output_schema(normalized),
            timeout_ms=self._timeout_ms(timeout_ms),
            created_by=created_by,
        )
        return definition_view(row)

    async def update_definition(
        self,
        definition_id: str,
        main_id: str,
        patch: dict[str, Any],
    ) -> dict[str, Any]:
        row = await self._repository.get_definition(definition_id, main_id)
        if row is None:
            raise DagWorkflowNotFoundError("workflow not found")
        if row.get("status") == "published" and patch.get("slug"):
            if str(patch["slug"]) != str(row.get("slug")):
                raise DagWorkflowConflictError("slug is immutable after publish")

        if row.get("status") == "draft":
            update: dict[str, Any] = {}
            if patch.get("name") is not None:
                name = _text(patch["name"], limit=120)
                if not name:
                    raise DagWorkflowValidationError("name is required")
                update["name"] = name
            if patch.get("description") is not None:
                update["description"] = _text(patch["description"], limit=4000)
            if patch.get("whenToUse") is not None:
                update["when_to_use"] = _text(patch["whenToUse"], limit=4000)
            if patch.get("timeoutMs") is not None:
                update["timeout_ms"] = self._timeout_ms(patch["timeoutMs"])
            if patch.get("graph") is not None:
                normalized = self._normalize(patch["graph"])
                update["graph"] = normalized
                update["input_schema"] = input_schema(normalized)
                update["output_schema"] = output_schema(normalized)
            if patch.get("discardDraft"):
                update["draft"] = None
            updated = await self._repository.update_definition(definition_id, main_id, update)
            if updated is None:
                raise DagWorkflowNotFoundError("workflow not found")
            return definition_view(updated)

        draft = dict(row.get("draft") or {})
        if patch.get("name") is not None:
            name = _text(patch["name"], limit=120)
            if not name:
                raise DagWorkflowValidationError("name is required")
            draft["name"] = name
        if patch.get("description") is not None:
            draft["description"] = _text(patch["description"], limit=4000)
        if patch.get("whenToUse") is not None:
            draft["when_to_use"] = _text(patch["whenToUse"], limit=4000)
        if patch.get("timeoutMs") is not None:
            draft["timeout_ms"] = self._timeout_ms(patch["timeoutMs"])
        if patch.get("graph") is not None:
            normalized = self._normalize(patch["graph"])
            draft["graph"] = normalized
            draft["input_schema"] = input_schema(normalized)
            draft["output_schema"] = output_schema(normalized)
        update = {"draft": None} if patch.get("discardDraft") else {"draft": draft}
        updated = await self._repository.update_definition(definition_id, main_id, update)
        if updated is None:
            raise DagWorkflowNotFoundError("workflow not found")
        return definition_view(updated)

    async def publish(self, definition_id: str, main_id: str, *, published_by: str = "") -> dict[str, Any]:
        row = await self._repository.get_definition(definition_id, main_id)
        if row is None:
            raise DagWorkflowNotFoundError("workflow not found")
        if row.get("status") == "published" and not row.get("draft"):
            raise DagWorkflowConflictError("workflow is already published without changes")
        if row.get("status") == "disabled" and not row.get("draft"):
            raise DagWorkflowConflictError("enable the workflow instead of publishing it")
        draft = dict(row.get("draft") or {})
        name = draft.get("name") or row.get("name") or ""
        description = draft.get("description") if draft.get("description") is not None else row.get("description") or ""
        when_to_use = draft.get("when_to_use") if draft.get("when_to_use") is not None else row.get("when_to_use") or ""
        graph = draft.get("graph") if isinstance(draft.get("graph"), dict) else row.get("graph")
        timeout_ms = draft.get("timeout_ms") or row.get("timeout_ms")
        normalized = self._normalize(graph)
        version = int(row.get("published_version") or 0) + 1
        tool_version = graph_version(normalized, name=name, description=description)
        await self._repository.add_version(
            definition_id=definition_id,
            main_id=main_id,
            version=version,
            name=name,
            description=description,
            when_to_use=when_to_use,
            graph=normalized,
            tool_version=tool_version,
            published_by=published_by,
        )
        from datetime import datetime, timezone
        updated = await self._repository.update_definition(definition_id, main_id, {
            "name": name,
            "description": description,
            "when_to_use": when_to_use,
            "graph": normalized,
            "input_schema": input_schema(normalized),
            "output_schema": output_schema(normalized),
            "timeout_ms": self._timeout_ms(timeout_ms),
            "status": "published",
            "published_version": version,
            "published_at": datetime.now(timezone.utc),
            "draft": None,
        })
        if updated is None:
            raise DagWorkflowNotFoundError("workflow not found")
        return definition_view(updated)

    async def disable(self, definition_id: str, main_id: str) -> dict[str, Any]:
        row = await self._repository.get_definition(definition_id, main_id)
        if row is None:
            raise DagWorkflowNotFoundError("workflow not found")
        if row.get("status") != "published":
            raise DagWorkflowConflictError("only a published workflow can be disabled")
        updated = await self._repository.update_definition(
            definition_id, main_id, {"status": "disabled"},
        )
        if updated is None:
            raise DagWorkflowNotFoundError("workflow not found")
        return definition_view(updated)

    async def enable(self, definition_id: str, main_id: str) -> dict[str, Any]:
        row = await self._repository.get_definition(definition_id, main_id)
        if row is None:
            raise DagWorkflowNotFoundError("workflow not found")
        if row.get("status") != "disabled":
            raise DagWorkflowConflictError("only a disabled workflow can be enabled")
        if int(row.get("published_version") or 0) < 1:
            raise DagWorkflowConflictError("publish the workflow before enabling it")
        updated = await self._repository.update_definition(
            definition_id, main_id, {"status": "published"},
        )
        if updated is None:
            raise DagWorkflowNotFoundError("workflow not found")
        return definition_view(updated)

    async def delete(self, definition_id: str, main_id: str) -> None:
        row = await self._repository.get_definition(definition_id, main_id)
        if row is None:
            raise DagWorkflowNotFoundError("workflow not found")
        if row.get("status") not in {"draft", "disabled"}:
            raise DagWorkflowConflictError("disable or keep the workflow as a draft before deleting")
        await self._repository.delete_definition(definition_id, main_id)

    async def test_run(
        self,
        definition_id: str,
        main_id: str,
        *,
        inputs: dict[str, Any] | None = None,
        model_instance_id: str = "",
        user_id: str = "",
    ) -> dict[str, Any]:
        row = await self._repository.get_definition(definition_id, main_id)
        if row is None:
            raise DagWorkflowNotFoundError("workflow not found")
        draft = dict(row.get("draft") or {})
        graph = draft.get("graph") if isinstance(draft.get("graph"), dict) else row.get("graph")
        normalized = self._normalize(graph)
        context = CapabilityExecutionContext(
            tenant_id=main_id,
            user_id=user_id or "admin",
            conversation_id="",
            kernel_session_id="",
            profile_version="",
            action_id=f"dagflow-test-{uuid4().hex}",
            model_instance_id=model_instance_id,
            turn_context={},
            cancel_event=asyncio.Event(),
        )
        result = await self._execute_definition(
            row=row, graph=normalized, arguments=dict(inputs or {}), context=context, source="test",
        )
        run = await self._repository.get_run(str(result.get("runId") or ""), main_id)
        if run is not None:
            result["status"] = run.get("status") or result.get("status")
            result["nodeResults"] = list(run.get("node_results") or [])
        return result

    async def execute_published(
        self,
        capability_ref: str,
        arguments: dict[str, Any],
        context: CapabilityExecutionContext,
    ) -> dict[str, Any]:
        match = _CAPABILITY_REF.fullmatch(str(capability_ref or ""))
        if not match:
            raise LookupError("unknown workflow capability")
        definition_id = match.group(1)
        row = await self._repository.get_definition(definition_id, context.tenant_id)
        if row is None or row.get("status") != "published":
            raise LookupError("workflow is not published")
        graph = self._normalize(row.get("graph"))
        return await self._execute_definition(
            row=row, graph=graph, arguments=dict(arguments or {}), context=context, source="model",
        )

    async def _execute_definition(
        self,
        *,
        row: dict[str, Any],
        graph: dict[str, Any],
        arguments: dict[str, Any],
        context: CapabilityExecutionContext,
        source: str,
    ) -> dict[str, Any]:
        run_id = uuid4().hex
        cancel_event = asyncio.Event()
        self._run_cancels[run_id] = cancel_event
        try:
            return await self._executor.execute(
                definition=row,
                graph=graph,
                arguments=arguments,
                context=context,
                source=source,
                timeout_ms=self._timeout_ms(row.get("timeout_ms")),
                run_id=run_id,
                cancel_event=cancel_event,
            )
        finally:
            self._run_cancels.pop(run_id, None)

    async def list_runs(
        self, main_id: str, *, definition_id: str | None = None, limit: int = 50,
    ) -> list[dict[str, Any]]:
        rows = await self._repository.list_runs(main_id, definition_id=definition_id, limit=limit)
        return [run_view(row) for row in rows]

    async def get_run(self, run_id: str, main_id: str) -> dict[str, Any]:
        row = await self._repository.get_run(run_id, main_id)
        if row is None:
            raise DagWorkflowNotFoundError("run not found")
        view = run_view(row)
        node_rows = await self._repository.list_node_runs(run_id, main_id)
        view["nodeRuns"] = [node_run_view(node) for node in node_rows]
        return view

    async def cancel_run(self, run_id: str, main_id: str) -> dict[str, Any]:
        row = await self._repository.get_run(run_id, main_id)
        if row is None:
            raise DagWorkflowNotFoundError("run not found")
        if row.get("status") != "running":
            return run_view(row)
        event = self._run_cancels.get(run_id)
        if event is not None:
            event.set()
        await self._repository.finish_run(
            run_id, main_id, status="cancelled", error="cancelled by administrator",
            if_status="running",
        )
        current = await self._repository.get_run(run_id, main_id)
        return run_view(current or row)

    async def _unique_slug(self, main_id: str, base: str) -> str:
        slug = base
        counter = 1
        while await self._repository.slug_exists(main_id, slug):
            counter += 1
            slug = f"{base}_{counter}"
            if len(slug) > 60:
                slug = f"{base[:50]}_{counter}"
        return slug

    @staticmethod
    def _normalize(graph: Any) -> dict[str, Any]:
        try:
            return normalize_graph(graph)
        except DagGraphError as exc:
            raise DagWorkflowValidationError(str(exc)) from exc
