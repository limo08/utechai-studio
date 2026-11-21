from __future__ import annotations

import asyncio

from app.api.routes import knowledge_documents


def test_list_documents_serializes_policy_filtered_list(monkeypatch) -> None:
    async def fake_load_visible_document_page(**kwargs):
        assert kwargs["current_user"]["main_id"] == "tenant"
        assert kwargs["action"] == "view"
        return 1, [{"_id": "doc-1"}]

    async def fake_serialize(doc, name_cache):
        return {"id": doc["_id"]}

    monkeypatch.setattr(knowledge_documents, "get_db", lambda: None)
    monkeypatch.setattr(
        knowledge_documents,
        "load_visible_document_page",
        fake_load_visible_document_page,
    )
    monkeypatch.setattr(
        knowledge_documents,
        "_serialize_with_account_names",
        fake_serialize,
    )

    result = asyncio.run(
        knowledge_documents.list_documents(
            page=1,
            pageSize=10,
            keyword="",
            fileType="",
            statusValue="",
            storageType="",
            directoryId=None,
            directoryScopeId=None,
            sortField="updatedAt",
            sortOrder="descend",
            includeDeleted=False,
            current_user={"main_id": "tenant"},
        )
    )

    assert result == {
        "items": [{"id": "doc-1"}],
        "total": 1,
        "page": 1,
        "pageSize": 10,
    }
