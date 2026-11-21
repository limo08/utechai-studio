from __future__ import annotations

import asyncio

from knowledge_acl.backend import async_policy
from knowledge_acl.backend.subjects import build_subject


def _subject(*, departments=(), roles=()):
    return build_subject(
        main_id="tenant", user_id="user-1", user_ids={"user-1"},
        department_ids=departments, role_ids=roles, settings={},
    )


def _install(monkeypatch, *, subject, bindings, directory_map=None, policies=()):
    async def fake_settings(main_id):
        return {"default_effect": "deny", "admin_full_access": True, "masking_enabled": True}

    async def fake_subject(main_id, user_id):
        return subject

    async def fake_directory_map(main_id, ids):
        return directory_map or {}

    async def fake_bindings(main_id, resource_ids=None):
        return list(bindings)

    async def fake_policies(main_id):
        return list(policies)

    async def fake_all_directories(main_id):
        return dict(directory_map or {})

    monkeypatch.setattr(async_policy, "load_settings", fake_settings)
    monkeypatch.setattr(async_policy, "fetch_all_directories", fake_all_directories)
    monkeypatch.setattr(async_policy, "resolve_subject", fake_subject)
    monkeypatch.setattr(async_policy, "fetch_directory_map", fake_directory_map)
    monkeypatch.setattr(async_policy, "fetch_bindings", fake_bindings)
    monkeypatch.setattr(async_policy, "fetch_field_policies", fake_policies)


def test_filter_visible_documents_uses_directory_acl(monkeypatch) -> None:
    directory_map = {
        "tech": {"_id": "tech", "path_ids": [], "parent_id": None},
        "sales": {"_id": "sales", "path_ids": [], "parent_id": None},
    }
    bindings = [{
        "resource_type": "directory", "resource_id": "tech",
        "subject_type": "department", "subject_id": "tech-dept",
        "permission": "view", "effect": "allow",
    }]
    _install(
        monkeypatch,
        subject=_subject(departments={"tech-dept"}),
        bindings=bindings,
        directory_map=directory_map,
    )
    policy = async_policy.AsyncKnowledgeAccessPolicy()
    ids = asyncio.run(policy.filter_visible_documents(
        main_id="tenant",
        user_id="user-1",
        documents=[
            {"_id": "doc-tech", "knowledge_base_id": "tech", "scope": "organization"},
            {"_id": "doc-sales", "knowledge_base_id": "sales", "scope": "organization"},
        ],
    ))
    assert ids == ["doc-tech"]


def test_filter_visible_documents_always_keeps_personal_rows(monkeypatch) -> None:
    _install(monkeypatch, subject=_subject(), bindings=[])
    policy = async_policy.AsyncKnowledgeAccessPolicy()
    ids = asyncio.run(policy.filter_visible_documents(
        main_id="tenant",
        user_id="user-1",
        documents=[{"_id": "personal-1", "scope": "personal"}],
    ))
    assert ids == ["personal-1"]


def test_mask_chunk_applies_redaction_policy(monkeypatch) -> None:
    policies = [{
        "resource_type": "all",
        "patterns": [{"regex": r"订单金额[:：]\s*[0-9,]+"}],
        "replacement": "[已脱敏]",
        "visible_to": [{"subject_type": "role", "subject_id": "boss"}],
    }]
    _install(monkeypatch, subject=_subject(roles={"staff"}), bindings=[], policies=policies)

    async def fake_load_document(main_id, document_id):
        return {"_id": document_id, "scope": "organization", "knowledge_base_id": ""}

    monkeypatch.setattr(
        async_policy.AsyncKnowledgeAccessPolicy,
        "_load_document",
        lambda self, main_id, document_id: fake_load_document(main_id, document_id),
    )
    policy = async_policy.AsyncKnowledgeAccessPolicy()
    result = asyncio.run(policy.mask_chunk(
        main_id="tenant", user_id="user-1",
        chunk={"text": "订单金额：99", "contextualText": "订单金额：99"},
        document_id="doc-1",
    ))
    assert result["text"] == "[已脱敏]"


def test_apply_document_query_uses_deny_and_default_deny(monkeypatch) -> None:
    directory_map = {
        "tech": {"_id": "tech", "path_ids": [], "parent_id": None},
        "tech-child": {"_id": "tech-child", "path_ids": ["tech"], "parent_id": "tech"},
        "sales": {"_id": "sales", "path_ids": [], "parent_id": None},
    }
    bindings = [{
        "resource_type": "directory", "resource_id": "tech-child",
        "subject_type": "department", "subject_id": "tech-dept",
        "permission": "view", "effect": "allow",
    }]

    async def fake_settings(main_id):
        return {"default_effect": "deny", "admin_full_access": True, "masking_enabled": True}

    async def fake_subject(main_id, user_id):
        return _subject(departments={"tech-dept"})

    async def fake_bindings(main_id, resource_ids=None):
        return list(bindings)

    async def fake_all_directories(main_id):
        return directory_map

    monkeypatch.setattr(async_policy, "load_settings", fake_settings)
    monkeypatch.setattr(async_policy, "resolve_subject", fake_subject)
    monkeypatch.setattr(async_policy, "fetch_bindings", fake_bindings)
    monkeypatch.setattr(async_policy, "fetch_all_directories", fake_all_directories)

    policy = async_policy.AsyncKnowledgeAccessPolicy()
    query = {"main_id": "tenant"}
    scoped = asyncio.run(policy.apply_document_query(
        query, main_id="tenant", user_id="user-1", action="view",
    ))
    assert "$and" in scoped
    allow_clause = [item for item in scoped["$and"] if "$or" in item][0]["$or"]
    assert {"knowledge_base_id": {"$in": ["tech-child"]}} in allow_clause


def test_apply_document_query_admin_bypasses(monkeypatch) -> None:
    async def fake_settings(main_id):
        return {"default_effect": "deny", "admin_full_access": True}

    async def fake_subject(main_id, user_id):
        from knowledge_acl.backend.subjects import build_subject
        return build_subject(
            main_id="tenant", user_id="admin-1", admin_ids={"admin-1"},
            is_admin=True, settings={"admin_full_access": True},
        )

    monkeypatch.setattr(async_policy, "load_settings", fake_settings)
    monkeypatch.setattr(async_policy, "resolve_subject", fake_subject)
    policy = async_policy.AsyncKnowledgeAccessPolicy(admin_mode=True)
    query = {"main_id": "tenant"}
    assert asyncio.run(policy.apply_document_query(
        query, main_id="tenant", user_id="admin-1", action="view",
    )) is query
