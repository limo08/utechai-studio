"""Mongo persistence for administrator-owned DSH workflow automation."""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any
from uuid import uuid4

from pymongo import ReturnDocument


DEFINITIONS_COLLECTION = "dsh_workflow_definitions"
RUNS_COLLECTION = "dsh_workflow_runs"
ACTIVE_RUN_STATUSES = ("starting", "running")
TERMINAL_RUN_STATUSES = ("completed", "failed", "cancelled", "interrupted")


def _iso(value: Any) -> str | None:
    if isinstance(value, datetime):
        return value.isoformat() + "Z"
    return None if value is None else str(value)


def definition_view(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row.get("definition_id"),
        "name": row.get("name") or "",
        "description": row.get("description") or "",
        "whenToUse": row.get("when_to_use") or "",
        "mode": row.get("mode") or "visual",
        "graph": row.get("graph"),
        "script": row.get("script") or "",
        "graphStale": bool(row.get("graph_stale")),
        "createdBy": row.get("created_by") or "",
        "createdAt": _iso(row.get("created_at")),
        "updatedAt": _iso(row.get("updated_at")),
    }


def run_view(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "runId": row.get("run_id"),
        "definitionId": row.get("definition_id"),
        "definitionName": row.get("definition_name") or "",
        "conversationId": row.get("conversation_id") or "",
        "kernelSessionId": row.get("kernel_session_id") or "",
        "status": row.get("status") or "starting",
        "events": row.get("events") or [],
        "result": row.get("result"),
        "error": row.get("error"),
        "agentsStarted": int(row.get("agents_started") or 0),
        "createdBy": row.get("created_by") or "",
        "startedAt": _iso(row.get("started_at")),
        "updatedAt": _iso(row.get("updated_at")),
        "endedAt": _iso(row.get("ended_at")),
    }


def result_snapshot(value: Any, max_chars: int) -> Any:
    """Keep Mongo/JSON responses bounded without truncating into invalid JSON."""
    if value is None:
        return None
    try:
        encoded = json.dumps(value, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        encoded = str(value)
    limit = max(1, int(max_chars))
    if len(encoded) <= limit:
        return value
    return {"truncated": True, "preview": encoded[:limit]}


class WorkflowAutomationRepository:
    def __init__(self, db: Any) -> None:
        self._db = db
        self._definitions = db[DEFINITIONS_COLLECTION]
        self._runs = db[RUNS_COLLECTION]

    async def ensure_indexes(self) -> None:
        await self._definitions.create_index("definition_id", unique=True)
        await self._definitions.create_index([("main_id", 1), ("updated_at", -1)])
        await self._runs.create_index("run_id", unique=True)
        await self._runs.create_index(
            [("main_id", 1), ("conversation_id", 1), ("started_at", -1)],
        )
        await self._runs.create_index([("main_id", 1), ("status", 1)])

    async def list_definitions(
        self, main_id: str, *, keyword: str = "", limit: int = 100,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {"main_id": main_id}
        needle = keyword.strip()
        if needle:
            pattern = re.escape(needle)
            query["$or"] = [
                {"name": {"$regex": pattern, "$options": "i"}},
                {"description": {"$regex": pattern, "$options": "i"}},
            ]
        cursor = (
            self._definitions.find(query)
            .sort("updated_at", -1)
            .limit(max(1, min(int(limit), 500)))
        )
        return [row async for row in cursor]

    async def get_definition(self, definition_id: str, main_id: str) -> dict[str, Any] | None:
        return await self._definitions.find_one({
            "definition_id": definition_id,
            "main_id": main_id,
        })

    async def create_definition(
        self, main_id: str, *, created_by: str, payload: dict[str, Any],
    ) -> dict[str, Any]:
        now = datetime.utcnow()
        row = {
            "definition_id": f"wfd-{uuid4()}",
            "main_id": main_id,
            "name": payload["name"],
            "description": payload.get("description") or "",
            "when_to_use": payload.get("when_to_use") or "",
            "mode": payload.get("mode") or "visual",
            "graph": payload.get("graph"),
            "script": payload.get("script") or "",
            "graph_stale": bool(payload.get("graph_stale")),
            "created_by": created_by,
            "created_at": now,
            "updated_at": now,
        }
        await self._definitions.insert_one(row)
        return row

    async def update_definition(
        self, definition_id: str, main_id: str, updates: dict[str, Any],
    ) -> dict[str, Any] | None:
        updates = {**updates, "updated_at": datetime.utcnow()}
        return await self._definitions.find_one_and_update(
            {"definition_id": definition_id, "main_id": main_id},
            {"$set": updates},
            return_document=ReturnDocument.AFTER,
        )

    async def delete_definition(self, definition_id: str, main_id: str) -> bool:
        result = await self._definitions.delete_one({
            "definition_id": definition_id,
            "main_id": main_id,
        })
        return result.deleted_count > 0

    async def create_run(self, document: dict[str, Any]) -> dict[str, Any]:
        await self._runs.insert_one(document)
        return document

    async def get_run(self, run_id: str, main_id: str) -> dict[str, Any] | None:
        return await self._runs.find_one({"run_id": run_id, "main_id": main_id})

    async def update_run(self, run_id: str, main_id: str, updates: dict[str, Any]) -> None:
        await self._runs.update_one(
            {"run_id": run_id, "main_id": main_id},
            {"$set": {**updates, "updated_at": datetime.utcnow()}},
        )

    async def list_runs(
        self,
        main_id: str,
        *,
        conversation_id: str | None = None,
        definition_id: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {"main_id": main_id}
        if conversation_id:
            query["conversation_id"] = conversation_id
        if definition_id:
            query["definition_id"] = definition_id
        cursor = (
            self._runs.find(query)
            .sort("started_at", -1)
            .limit(max(1, min(int(limit), 200)))
        )
        return [row async for row in cursor]

    async def active_run_count(self, main_id: str) -> int:
        return await self._runs.count_documents({
            "main_id": main_id,
            "status": {"$in": list(ACTIVE_RUN_STATUSES)},
        })

    async def recoverable_runs(self, *, limit: int = 50) -> list[dict[str, Any]]:
        cursor = self._runs.find({
            "status": {"$in": list(ACTIVE_RUN_STATUSES)},
        }).sort("started_at", 1).limit(max(1, min(int(limit), 200)))
        return [row async for row in cursor]
