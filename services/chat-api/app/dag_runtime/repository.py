"""Mongo persistence for the isolated DAG workflow module.

This module owns only ``dag_workflow_*`` collections. The existing DSH workflow
automation (``dsh_workflow_*``) is intentionally never touched.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from pymongo import ReturnDocument

DEFINITIONS_COLLECTION = "dag_workflow_definitions"
VERSIONS_COLLECTION = "dag_workflow_versions"
RUNS_COLLECTION = "dag_workflow_runs"
NODE_RUNS_COLLECTION = "dag_workflow_node_runs"
SHARES_COLLECTION = "dag_workflow_shares"

DEFINITION_STATUSES = ("draft", "published", "disabled")
TERMINAL_RUN_STATUSES = ("completed", "failed", "cancelled")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: Any) -> str | None:
    if isinstance(value, datetime):
        return value.isoformat()
    return None if value is None else str(value)


def _draft(doc: dict[str, Any]) -> dict[str, Any] | None:
    draft = doc.get("draft")
    return dict(draft) if isinstance(draft, dict) else None


def definition_view(doc: dict[str, Any]) -> dict[str, Any]:
    draft = _draft(doc)
    active_graph = doc.get("graph")
    editable_graph = draft.get("graph") if draft and draft.get("graph") is not None else active_graph
    schema_source = draft if draft and draft.get("graph") is not None else doc
    return {
        "id": doc.get("definition_id"),
        "slug": doc.get("slug") or "",
        "toolName": f"dagflow_{doc.get('slug') or ''}" if doc.get("slug") else "",
        "name": (draft or {}).get("name") or doc.get("name") or "",
        "description": (draft or {}).get("description") or doc.get("description") or "",
        "whenToUse": (
            (draft or {}).get("whenToUse")
            or (draft or {}).get("when_to_use")
            or doc.get("when_to_use") or ""
        ),
        "status": doc.get("status") or "draft",
        "version": int(doc.get("published_version") or 0),
        "graph": active_graph,
        "draftGraph": draft.get("graph") if draft else None,
        "hasDraft": bool(draft),
        "editorGraph": editable_graph,
        "inputSchema": schema_source.get("input_schema") or {},
        "outputSchema": schema_source.get("output_schema") or {},
        "timeoutMs": int((draft or {}).get("timeout_ms") or doc.get("timeout_ms") or 300_000),
        "createdBy": doc.get("created_by") or "",
        "createdAt": _iso(doc.get("created_at")),
        "updatedAt": _iso(doc.get("updated_at")),
        "publishedAt": _iso(doc.get("published_at")),
    }


def version_view(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "definitionId": doc.get("definition_id"),
        "version": int(doc.get("version") or 0),
        "name": doc.get("name") or "",
        "description": doc.get("description") or "",
        "graph": doc.get("graph"),
        "toolVersion": doc.get("tool_version") or "",
        "publishedBy": doc.get("published_by") or "",
        "publishedAt": _iso(doc.get("published_at")),
    }


def share_view(doc: dict[str, Any], *, include_snapshot: bool = False) -> dict[str, Any]:
    view: dict[str, Any] = {
        "shareId": doc.get("_id"),
        "definitionId": doc.get("definition_id"),
        "status": doc.get("status") or "active",
        "createdBy": doc.get("created_by") or "",
        "createdAt": _iso(doc.get("created_at")),
        "expiresAt": _iso(doc.get("expires_at")),
        "revokedAt": _iso(doc.get("revoked_at")),
        "lastViewedAt": _iso(doc.get("last_viewed_at")),
    }
    snapshot = doc.get("snapshot") if isinstance(doc.get("snapshot"), dict) else {}
    view["name"] = snapshot.get("name") or ""
    if include_snapshot:
        view["snapshot"] = snapshot
    return view


def run_view(doc: dict[str, Any]) -> dict[str, Any]:
    started = doc.get("started_at")
    ended = doc.get("ended_at")
    duration_ms = doc.get("duration_ms")
    if duration_ms is None and isinstance(started, datetime) and isinstance(ended, datetime):
        duration_ms = int((ended - started).total_seconds() * 1000)
    return {
        "runId": doc.get("run_id"),
        "definitionId": doc.get("definition_id"),
        "definitionName": doc.get("definition_name") or "",
        "definitionVersion": int(doc.get("definition_version") or 0),
        "status": doc.get("status") or "running",
        "source": doc.get("source") or "model",
        "conversationId": doc.get("conversation_id") or "",
        "userId": doc.get("user_id") or "",
        "inputs": doc.get("inputs") or {},
        "outputs": doc.get("outputs"),
        "error": doc.get("error"),
        "nodeResults": doc.get("node_results") or [],
        "startedAt": _iso(started),
        "updatedAt": _iso(doc.get("updated_at")),
        "endedAt": _iso(ended),
        "durationMs": duration_ms,
    }


def node_run_view(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "runId": doc.get("run_id"),
        "sequence": int(doc.get("sequence") or 0),
        "nodeId": doc.get("node_id"),
        "type": doc.get("node_type"),
        "title": doc.get("title") or "",
        "status": doc.get("status") or "",
        "output": doc.get("output"),
        "error": doc.get("error") or "",
        "durationMs": doc.get("duration_ms"),
        "startedAt": _iso(doc.get("started_at")),
        "endedAt": _iso(doc.get("ended_at")),
    }


class DagWorkflowRepository:
    def __init__(self, db: Any) -> None:
        self._db = db

    async def ensure_indexes(self) -> None:
        await self._db[DEFINITIONS_COLLECTION].create_index(
            [("main_id", 1), ("slug", 1)], unique=True, name="uniq_dagflow_tenant_slug",
        )
        await self._db[DEFINITIONS_COLLECTION].create_index(
            [("main_id", 1), ("status", 1)], name="idx_dagflow_tenant_status",
        )
        await self._db[VERSIONS_COLLECTION].create_index(
            [("definition_id", 1), ("version", 1)], unique=True, name="uniq_dagflow_version",
        )
        await self._db[RUNS_COLLECTION].create_index(
            [("main_id", 1), ("definition_id", 1), ("started_at", -1)], name="idx_dagflow_runs",
        )
        await self._db[NODE_RUNS_COLLECTION].create_index(
            [("run_id", 1), ("sequence", 1)], name="idx_dagflow_node_runs",
        )
        await self._db[SHARES_COLLECTION].create_index(
            [("main_id", 1), ("token_hash", 1)], unique=True, name="uniq_dagflow_share_token",
        )
        await self._db[SHARES_COLLECTION].create_index(
            [("main_id", 1), ("definition_id", 1), ("created_at", -1)], name="idx_dagflow_shares",
        )

    async def create_definition(
        self,
        *,
        main_id: str,
        definition_id: str,
        slug: str,
        name: str,
        description: str,
        when_to_use: str,
        graph: dict[str, Any],
        input_schema: dict[str, Any],
        output_schema: dict[str, Any],
        timeout_ms: int,
        created_by: str,
    ) -> dict[str, Any]:
        now = _now()
        doc = {
            "definition_id": definition_id,
            "main_id": main_id,
            "slug": slug,
            "name": name,
            "description": description,
            "when_to_use": when_to_use,
            "status": "draft",
            "graph": graph,
            "draft": None,
            "input_schema": input_schema,
            "output_schema": output_schema,
            "timeout_ms": timeout_ms,
            "published_version": 0,
            "created_by": created_by,
            "created_at": now,
            "updated_at": now,
            "published_at": None,
        }
        await self._db[DEFINITIONS_COLLECTION].insert_one(doc)
        return doc

    async def get_definition(self, definition_id: str, main_id: str) -> dict[str, Any] | None:
        return await self._db[DEFINITIONS_COLLECTION].find_one(
            {"definition_id": definition_id, "main_id": main_id}
        )

    async def slug_exists(self, main_id: str, slug: str) -> bool:
        return await self._db[DEFINITIONS_COLLECTION].find_one(
            {"main_id": main_id, "slug": slug}, {"_id": 1}
        ) is not None

    async def list_definitions(
        self, main_id: str, *, keyword: str = "", limit: int = 100,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {"main_id": main_id}
        if keyword.strip():
            query["$or"] = [
                {"name": {"$regex": keyword.strip(), "$options": "i"}},
                {"description": {"$regex": keyword.strip(), "$options": "i"}},
                {"slug": {"$regex": keyword.strip(), "$options": "i"}},
            ]
        rows = await self._db[DEFINITIONS_COLLECTION].find(query).sort("updated_at", -1).to_list(length=limit)
        return rows

    async def update_definition(
        self, definition_id: str, main_id: str, update: dict[str, Any],
    ) -> dict[str, Any] | None:
        update = dict(update)
        update["updated_at"] = _now()
        return await self._db[DEFINITIONS_COLLECTION].find_one_and_update(
            {"definition_id": definition_id, "main_id": main_id},
            {"$set": update},
            return_document=ReturnDocument.AFTER,
        )

    async def delete_definition(self, definition_id: str, main_id: str) -> bool:
        result = await self._db[DEFINITIONS_COLLECTION].delete_one(
            {"definition_id": definition_id, "main_id": main_id}
        )
        return bool(result.deleted_count)

    async def add_version(
        self,
        *,
        definition_id: str,
        main_id: str,
        version: int,
        name: str,
        description: str,
        when_to_use: str,
        graph: dict[str, Any],
        tool_version: str,
        published_by: str,
    ) -> None:
        now = _now()
        await self._db[VERSIONS_COLLECTION].update_one(
            {"definition_id": definition_id, "version": version},
            {"$setOnInsert": {
                "definition_id": definition_id,
                "main_id": main_id,
                "version": version,
                "name": name,
                "description": description,
                "when_to_use": when_to_use,
                "graph": graph,
                "tool_version": tool_version,
                "published_by": published_by,
                "published_at": now,
            }},
            upsert=True,
        )

    async def list_versions(self, definition_id: str, main_id: str) -> list[dict[str, Any]]:
        return await self._db[VERSIONS_COLLECTION].find(
            {"definition_id": definition_id, "main_id": main_id}
        ).sort("version", -1).to_list(length=200)

    async def list_published(self, main_id: str) -> list[dict[str, Any]]:
        return await self._db[DEFINITIONS_COLLECTION].find(
            {"main_id": main_id, "status": "published"}
        ).to_list(length=500)

    async def create_share(
        self,
        *,
        main_id: str,
        share_id: str,
        definition_id: str,
        token_hash: str,
        snapshot: dict[str, Any],
        created_by: str,
        expires_at: datetime | None,
    ) -> dict[str, Any]:
        now = _now()
        doc = {
            "_id": share_id,
            "main_id": main_id,
            "definition_id": definition_id,
            "token_hash": token_hash,
            "snapshot": snapshot,
            "status": "active",
            "created_by": created_by,
            "created_at": now,
            "expires_at": expires_at,
            "revoked_at": None,
            "last_viewed_at": None,
        }
        await self._db[SHARES_COLLECTION].insert_one(doc)
        return doc

    async def get_share_by_token_hash(self, main_id: str, token_hash: str) -> dict[str, Any] | None:
        return await self._db[SHARES_COLLECTION].find_one({
            "main_id": main_id,
            "token_hash": token_hash,
        })

    async def list_shares(self, definition_id: str, main_id: str) -> list[dict[str, Any]]:
        return await self._db[SHARES_COLLECTION].find(
            {"definition_id": definition_id, "main_id": main_id}
        ).sort("created_at", -1).to_list(length=100)

    async def revoke_share(
        self, share_id: str, definition_id: str, main_id: str,
    ) -> dict[str, Any] | None:
        return await self._db[SHARES_COLLECTION].find_one_and_update(
            {
                "_id": share_id,
                "definition_id": definition_id,
                "main_id": main_id,
                "status": "active",
            },
            {"$set": {
                "status": "revoked",
                "revoked_at": _now(),
            }},
            return_document=ReturnDocument.AFTER,
        )

    async def mark_share_viewed(self, share_id: str, main_id: str) -> None:
        await self._db[SHARES_COLLECTION].update_one(
            {"_id": share_id, "main_id": main_id},
            {"$set": {"last_viewed_at": _now()}},
        )

    async def create_run(
        self,
        *,
        run_id: str,
        main_id: str,
        user_id: str,
        definition_id: str,
        definition_name: str,
        definition_version: int,
        source: str,
        conversation_id: str,
        inputs: dict[str, Any],
    ) -> dict[str, Any]:
        now = _now()
        doc = {
            "run_id": run_id,
            "main_id": main_id,
            "user_id": user_id,
            "definition_id": definition_id,
            "definition_name": definition_name,
            "definition_version": definition_version,
            "source": source,
            "conversation_id": conversation_id,
            "status": "running",
            "inputs": inputs,
            "outputs": None,
            "error": None,
            "node_results": [],
            "started_at": now,
            "updated_at": now,
            "ended_at": None,
            "duration_ms": None,
        }
        await self._db[RUNS_COLLECTION].insert_one(doc)
        return doc

    async def update_run(
        self,
        run_id: str,
        main_id: str,
        update: dict[str, Any],
    ) -> None:
        update = dict(update)
        update["updated_at"] = _now()
        await self._db[RUNS_COLLECTION].update_one(
            {"run_id": run_id, "main_id": main_id}, {"$set": update}
        )

    async def add_node_result(
        self,
        *,
        run_id: str,
        main_id: str,
        sequence: int,
        node_id: str,
        node_type: str,
        title: str,
        status: str,
        started_at: datetime,
        ended_at: datetime | None,
        output: Any = None,
        error: str = "",
    ) -> None:
        now = _now()
        ended = ended_at or now
        doc = {
            "run_id": run_id,
            "main_id": main_id,
            "sequence": sequence,
            "node_id": node_id,
            "node_type": node_type,
            "title": title,
            "status": status,
            "started_at": started_at,
            "ended_at": ended,
            "duration_ms": int((ended - started_at).total_seconds() * 1000),
            "output": output,
            "error": error,
        }
        await self._db[NODE_RUNS_COLLECTION].insert_one(doc)
        summary = {
            "nodeId": node_id,
            "type": node_type,
            "title": title,
            "status": status,
            "durationMs": doc["duration_ms"],
            "output": output,
            "error": error,
        }
        await self._db[RUNS_COLLECTION].update_one(
            {"run_id": run_id, "main_id": main_id},
            {"$push": {"node_results": summary}, "$set": {"updated_at": now}},
        )

    async def finish_run(
        self,
        run_id: str,
        main_id: str,
        *,
        status: str,
        outputs: Any = None,
        error: str | None = None,
        if_status: str | None = None,
    ) -> bool:
        now = _now()
        query: dict[str, Any] = {"run_id": run_id, "main_id": main_id}
        if if_status is not None:
            query["status"] = if_status
        row = await self._db[RUNS_COLLECTION].find_one({"run_id": run_id, "main_id": main_id})
        started = row.get("started_at") if row else None
        duration_ms = int((now - started).total_seconds() * 1000) if isinstance(started, datetime) else None
        result = await self._db[RUNS_COLLECTION].update_one(
            query,
            {"$set": {
                "status": status,
                "outputs": outputs,
                "error": error,
                "ended_at": now,
                "updated_at": now,
                "duration_ms": duration_ms,
            }},
        )
        return bool(getattr(result, "matched_count", getattr(result, "modified_count", 0)))

    async def get_run(self, run_id: str, main_id: str) -> dict[str, Any] | None:
        return await self._db[RUNS_COLLECTION].find_one({"run_id": run_id, "main_id": main_id})

    async def list_runs(
        self,
        main_id: str,
        *,
        definition_id: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {"main_id": main_id}
        if definition_id:
            query["definition_id"] = definition_id
        return await self._db[RUNS_COLLECTION].find(query).sort("started_at", -1).to_list(length=limit)

    async def list_node_runs(self, run_id: str, main_id: str) -> list[dict[str, Any]]:
        return await self._db[NODE_RUNS_COLLECTION].find(
            {"run_id": run_id, "main_id": main_id}
        ).sort("sequence", 1).to_list(length=500)
