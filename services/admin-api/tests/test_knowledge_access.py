from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.product.extensions import community_extension
from app.services import knowledge_access


def _install_policy(monkeypatch, policy) -> None:
    monkeypatch.setattr(
        knowledge_access,
        "get_admin_product_extension",
        lambda: SimpleNamespace(knowledge_access_policy=policy),
    )


CURRENT_USER = {"main_id": "tenant", "_id": "user-1"}


class _BulkPolicy:
    async def require_view(self, *, main_id, user_id, document_id):  # pragma: no cover
        raise AssertionError("bulk policy should not fall back to require_view")

    async def filter_visible_documents(self, *, main_id, user_id, documents):
        assert main_id == "tenant"
        assert user_id == "user-1"
        return ["doc-2"]


class _DenyPolicy:
    async def require_view(self, *, main_id, user_id, document_id):
        raise PermissionError("denied")


class _QueryPolicy:
    async def apply_document_query(self, query, *, main_id, user_id, action):
        assert main_id == "tenant"
        assert user_id == "user-1"
        assert action == "view"
        return {"visibility": {"$ne": "restricted"}}


class _DirectoryPolicy:
    async def filter_visible_directories(self, *, main_id, user_id, directories):
        return ["child"]


class _NoopPolicy:
    async def require_view(self, *, main_id, user_id, document_id):
        return None


def test_community_extension_has_no_knowledge_policy() -> None:
    assert community_extension().knowledge_access_policy is None


def test_filter_visible_documents_allows_everything_without_policy(monkeypatch) -> None:
    _install_policy(monkeypatch, None)
    rows = [{"_id": "doc-1"}, {"_id": "doc-2"}]

    assert asyncio.run(knowledge_access.filter_visible_documents(CURRENT_USER, rows)) == rows


def test_filter_visible_documents_uses_bulk_policy(monkeypatch) -> None:
    _install_policy(monkeypatch, _BulkPolicy())
    rows = [{"_id": "doc-1"}, {"_id": "doc-2"}]

    visible = asyncio.run(knowledge_access.filter_visible_documents(CURRENT_USER, rows))

    assert visible == [{"_id": "doc-2"}]


def test_require_document_access_maps_permission_error_to_403(monkeypatch) -> None:
    _install_policy(monkeypatch, _DenyPolicy())

    with pytest.raises(HTTPException) as excinfo:
        asyncio.run(knowledge_access.require_document_access(CURRENT_USER, "doc-1"))

    assert excinfo.value.status_code == 403
    assert excinfo.value.detail == "knowledge_forbidden"


def test_apply_document_query_ands_policy_fragment(monkeypatch) -> None:
    _install_policy(monkeypatch, _QueryPolicy())
    query = {"main_id": "tenant", "deleted_at": None}

    scoped = asyncio.run(
        knowledge_access.apply_document_query(query, CURRENT_USER, action="view")
    )

    assert scoped == {"$and": [query, {"visibility": {"$ne": "restricted"}}]}


def test_apply_document_query_is_unchanged_without_policy(monkeypatch) -> None:
    _install_policy(monkeypatch, None)
    query = {"main_id": "tenant"}

    assert asyncio.run(knowledge_access.apply_document_query(query, CURRENT_USER)) is query


def test_directory_tree_is_pruned_without_explicit_policy(monkeypatch) -> None:
    _install_policy(monkeypatch, _NoopPolicy())
    roots = [
        {
            "id": "empty",
            "totalDocumentCount": 0,
            "children": [{"id": "empty-child", "totalDocumentCount": 0, "children": []}],
        },
        {"id": "visible", "totalDocumentCount": 2, "children": []},
    ]

    result = asyncio.run(
        knowledge_access.filter_visible_directory_tree(CURRENT_USER, roots, [])
    )

    assert [node["id"] for node in result] == ["visible"]


def test_directory_tree_uses_explicit_allowlist_and_keeps_ancestors(monkeypatch) -> None:
    _install_policy(monkeypatch, _DirectoryPolicy())
    roots = [
        {
            "id": "parent",
            "totalDocumentCount": 1,
            "children": [{"id": "child", "totalDocumentCount": 1, "children": []}],
        },
        {"id": "hidden", "totalDocumentCount": 1, "children": []},
    ]

    result = asyncio.run(
        knowledge_access.filter_visible_directory_tree(CURRENT_USER, roots, [])
    )

    assert [node["id"] for node in result] == ["parent"]
    assert [node["id"] for node in result[0]["children"]] == ["child"]


def test_require_configured_policy_fails_closed(monkeypatch) -> None:
    _install_policy(monkeypatch, None)
    monkeypatch.setenv("KNOWLEDGE_ACL_REQUIRED", "true")

    with pytest.raises(RuntimeError, match="KNOWLEDGE_ACL_REQUIRED"):
        knowledge_access.require_configured_policy()


def test_require_configured_policy_allows_community_by_default(monkeypatch) -> None:
    _install_policy(monkeypatch, None)
    monkeypatch.delenv("KNOWLEDGE_ACL_REQUIRED", raising=False)

    knowledge_access.require_configured_policy()
