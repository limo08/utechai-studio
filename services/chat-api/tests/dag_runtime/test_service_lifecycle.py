from __future__ import annotations

import asyncio
import copy
import re
from datetime import datetime
from types import SimpleNamespace

import pytest

from app.dag_runtime.catalog import DagWorkflowCatalog
from app.dag_runtime.service import DagWorkflowNotFoundError, DagWorkflowService
from app.enterprise_capabilities.runtime import CapabilityExecutionContext


def _matches(doc: dict, query: dict) -> bool:
    for key, expected in query.items():
        if key == "$or":
            if not any(_matches(doc, item) for item in expected):
                return False
            continue
        actual = doc.get(key)
        if isinstance(expected, dict):
            if "$regex" in expected:
                flags = re.IGNORECASE if "i" in str(expected.get("$options") or "") else 0
                if not re.search(str(expected["$regex"]), str(actual or ""), flags):
                    return False
            elif "$in" in expected:
                if actual not in expected["$in"]:
                    return False
            elif actual != expected:
                return False
        elif actual != expected:
            return False
    return True


def _apply(doc: dict, update: dict) -> None:
    for key, value in (update.get("$setOnInsert") or {}).items():
        doc.setdefault(key, copy.deepcopy(value))
    for key, value in (update.get("$set") or {}).items():
        doc[key] = copy.deepcopy(value)
    for key, value in (update.get("$push") or {}).items():
        doc.setdefault(key, []).append(copy.deepcopy(value))


class _Cursor:
    def __init__(self, docs: list[dict], query: dict) -> None:
        self._docs = [doc for doc in docs if _matches(doc, query)]
        self._sort: tuple[str, int] | None = None

    def sort(self, key: str, direction: int = -1) -> "_Cursor":
        self._sort = (key, direction)
        return self

    async def to_list(self, length: int | None = None) -> list[dict]:
        docs = list(self._docs)
        if self._sort:
            key, direction = self._sort
            docs.sort(
                key=lambda doc: (doc.get(key) is None, doc.get(key)),
                reverse=direction < 0,
            )
        if length is not None:
            docs = docs[:length]
        return [copy.deepcopy(doc) for doc in docs]


class _Collection:
    def __init__(self) -> None:
        self.docs: list[dict] = []

    async def create_index(self, *args, **kwargs):
        return None

    async def insert_one(self, doc: dict):
        self.docs.append(copy.deepcopy(doc))
        return SimpleNamespace(inserted_id=len(self.docs))

    async def find_one(self, query: dict, projection: dict | None = None):
        for doc in self.docs:
            if _matches(doc, query):
                return copy.deepcopy(doc)
        return None

    def find(self, query: dict) -> _Cursor:
        return _Cursor(self.docs, query)

    async def update_one(self, query: dict, update: dict, upsert: bool = False):
        for doc in self.docs:
            if _matches(doc, query):
                _apply(doc, update)
                return SimpleNamespace(modified_count=1, upserted_id=None)
        if upsert:
            doc = {key: value for key, value in query.items() if not key.startswith("$")}
            _apply(doc, update)
            self.docs.append(doc)
            return SimpleNamespace(modified_count=0, upserted_id=len(self.docs))
        return SimpleNamespace(modified_count=0, upserted_id=None)

    async def find_one_and_update(self, query: dict, update: dict, return_document=None):
        for doc in self.docs:
            if _matches(doc, query):
                _apply(doc, update)
                return copy.deepcopy(doc)
        return None

    async def delete_one(self, query: dict):
        for index, doc in enumerate(self.docs):
            if _matches(doc, query):
                del self.docs[index]
                return SimpleNamespace(deleted_count=1)
        return SimpleNamespace(deleted_count=0)


class FakeDb:
    def __init__(self) -> None:
        self.collections: dict[str, _Collection] = {}

    def __getitem__(self, name: str) -> _Collection:
        return self.collections.setdefault(name, _Collection())


class FakeInternal:
    async def execute(self, capability_ref, arguments, context):
        return {"success": True, "echo": arguments}


def _settings() -> SimpleNamespace:
    return SimpleNamespace(
        DAG_WORKFLOW_DEFAULT_RUNTIME_SECONDS=300,
        DAG_WORKFLOW_MAX_RUNTIME_SECONDS=1800,
    )


def _context() -> CapabilityExecutionContext:
    return CapabilityExecutionContext(
        tenant_id="tenant", user_id="user", conversation_id="c1",
        kernel_session_id="s1", profile_version="p1", action_id="a1",
        cancel_event=asyncio.Event(),
    )


def _service(db: FakeDb) -> DagWorkflowService:
    return DagWorkflowService(db=db, internal_capabilities=FakeInternal(), settings=_settings())


def test_publish_exposes_tool_executes_and_disable_hides_it():
    db = FakeDb()
    service = _service(db)
    created = asyncio.run(service.create_definition("tenant", name="Refund Policy Check"))
    assert created["status"] == "draft"
    definition_id = created["id"]
    assert created["toolName"].startswith("dagflow_")

    published = asyncio.run(service.publish(definition_id, "tenant"))
    assert published["status"] == "published"
    assert published["version"] == 1

    catalog = DagWorkflowCatalog(db)
    entries = asyncio.run(catalog.list_enabled("tenant", "user"))
    assert len(entries) == 1
    assert entries[0].capability_ref == f"dagflow.{definition_id}@v1"
    assert entries[0].tool_name == published["toolName"]
    assert entries[0].domain == "dagflow"
    assert entries[0].risk_level == "write"

    result = asyncio.run(service.execute_published(
        entries[0].capability_ref, {"input": "hello"}, _context(),
    ))
    assert result["success"] is True
    assert result["outputs"] == {"result": "hello"}
    run = asyncio.run(service.get_run(result["runId"], "tenant"))
    assert run["source"] == "model"
    assert run["definitionVersion"] == 1
    assert [item["nodeId"] for item in run["nodeRuns"]] == ["end"]

    asyncio.run(service.disable(definition_id, "tenant"))
    assert asyncio.run(catalog.list_enabled("tenant", "user")) == []
    with pytest.raises(LookupError):
        asyncio.run(service.execute_published(entries[0].capability_ref, {"input": "x"}, _context()))

    asyncio.run(service.enable(definition_id, "tenant"))
    assert len(asyncio.run(catalog.list_enabled("tenant", "user"))) == 1


def test_published_edits_are_drafted_and_versioned():
    db = FakeDb()
    service = _service(db)
    created = asyncio.run(service.create_definition("tenant", name="Invoice Review"))
    definition_id = created["id"]
    published = asyncio.run(service.publish(definition_id, "tenant"))
    original_graph = copy.deepcopy(published["graph"])

    edited = asyncio.run(service.update_definition(
        definition_id, "tenant", {"name": "Invoice Review v2"},
    ))
    assert edited["status"] == "published"
    assert edited["hasDraft"] is True
    assert edited["graph"] == original_graph
    assert edited["draftGraph"] is None
    assert edited["editorGraph"] == original_graph
    assert edited["inputSchema"] == published["inputSchema"]
    assert edited["name"] == "Invoice Review v2"

    republished = asyncio.run(service.publish(definition_id, "tenant"))
    assert republished["version"] == 2
    assert republished["hasDraft"] is False
    versions = asyncio.run(service.list_versions(definition_id, "tenant"))
    assert [item["version"] for item in versions] == [2, 1]

    with pytest.raises(Exception):
        asyncio.run(service.delete(definition_id, "tenant"))
    asyncio.run(service.disable(definition_id, "tenant"))
    asyncio.run(service.delete(definition_id, "tenant"))
    with pytest.raises(DagWorkflowNotFoundError):
        asyncio.run(service.get_definition(definition_id, "tenant"))


def test_draft_workflow_is_not_callable():
    db = FakeDb()
    service = _service(db)
    created = asyncio.run(service.create_definition("tenant", name="Draft Only"))
    definition_id = created["id"]
    with pytest.raises(LookupError):
        asyncio.run(service.execute_published(f"dagflow.{definition_id}@v1", {}, _context()))


def test_slug_is_unique_within_a_tenant():
    db = FakeDb()
    service = _service(db)
    first = asyncio.run(service.create_definition("tenant-a", name="Same Name"))
    second = asyncio.run(service.create_definition("tenant-a", name="Same Name"))
    other = asyncio.run(service.create_definition("tenant-b", name="Same Name"))
    assert first["slug"] != second["slug"]
    assert first["slug"].startswith("same_name_")
    assert other["slug"].startswith("same_name_")


def test_cancelled_run_is_not_overwritten_by_late_completion():
    from app.dag_runtime.repository import DagWorkflowRepository

    db = FakeDb()
    repository = DagWorkflowRepository(db)

    async def scenario():
        await repository.create_run(
            run_id="run-1", main_id="tenant", user_id="user",
            definition_id="definition", definition_name="Flow",
            definition_version=1, source="model", conversation_id="", inputs={},
        )
        await repository.finish_run(
            "run-1", "tenant", status="cancelled", error="cancelled", if_status="running",
        )
        await repository.finish_run(
            "run-1", "tenant", status="completed", outputs={"ok": True}, if_status="running",
        )
        return await repository.get_run("run-1", "tenant")

    row = asyncio.run(scenario())
    assert row["status"] == "cancelled"
    assert row["outputs"] is None
