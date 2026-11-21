from __future__ import annotations

from knowledge_acl.backend.engine import (
    directory_scope_ids,
    evaluate_resource,
)
from knowledge_acl.backend.subjects import build_subject


def _subject(*, departments=(), roles=(), is_admin=False):
    return build_subject(
        main_id="tenant",
        user_id="user-1",
        user_ids={"user-1"},
        department_ids=departments,
        role_ids=roles,
        is_admin=is_admin,
        settings={"superuser_role_ids": []},
    )


def test_unprotected_resource_uses_tenant_default_allow() -> None:
    decision = evaluate_resource(
        subject=_subject(departments={"sales"}),
        bindings=[],
        settings={"default_effect": "allow"},
        action="view",
        document_id="doc-1",
    )
    assert decision.allowed is True
    assert decision.protected is False


def test_unprotected_resource_can_default_deny() -> None:
    decision = evaluate_resource(
        subject=_subject(departments={"sales"}),
        bindings=[],
        settings={"default_effect": "deny"},
        action="view",
        document_id="doc-1",
    )
    assert decision.allowed is False
    assert decision.reason == "tenant_default"


def test_department_allow_on_directory_applies_to_descendant_document() -> None:
    bindings = [{
        "resource_type": "directory",
        "resource_id": "tech",
        "subject_type": "department",
        "subject_id": "tech-dept",
        "permission": "view",
        "effect": "allow",
    }]
    decision = evaluate_resource(
        subject=_subject(departments={"tech-dept"}),
        bindings=bindings,
        settings={"default_effect": "deny"},
        action="view",
        document_id="doc-1",
        directory_ids={"tech-child", "tech"},
    )
    assert decision.allowed is True
    assert decision.reason == "explicit_allow"


def test_deny_overrides_allow_for_same_resource() -> None:
    bindings = [
        {
            "resource_type": "directory", "resource_id": "tech",
            "subject_type": "everyone", "subject_id": "",
            "permission": "view", "effect": "allow",
        },
        {
            "resource_type": "directory", "resource_id": "tech",
            "subject_type": "department", "subject_id": "sales",
            "permission": "view", "effect": "deny",
        },
    ]
    decision = evaluate_resource(
        subject=_subject(departments={"sales"}),
        bindings=bindings,
        settings={"default_effect": "allow"},
        action="view",
        directory_ids={"tech"},
    )
    assert decision.allowed is False
    assert decision.reason == "explicit_deny"


def test_manage_requires_manage_or_higher_allow() -> None:
    bindings = [{
        "resource_type": "document", "resource_id": "doc-1",
        "subject_type": "user", "subject_id": "user-1",
        "permission": "view", "effect": "allow",
    }]
    decision = evaluate_resource(
        subject=_subject(),
        bindings=bindings,
        settings={},
        action="manage",
        document_id="doc-1",
    )
    assert decision.allowed is False


def test_admin_full_access_bypasses_acl() -> None:
    bindings = [{
        "resource_type": "document", "resource_id": "doc-1",
        "subject_type": "everyone", "subject_id": "",
        "permission": "manage", "effect": "deny",
    }]
    decision = evaluate_resource(
        subject=_subject(is_admin=True),
        bindings=bindings,
        settings={"admin_full_access": True},
        action="view",
        document_id="doc-1",
    )
    assert decision.allowed is True
    assert decision.reason == "admin_full_access"


def test_directory_scope_includes_path_ancestors() -> None:
    rows = {
        "root": {"_id": "root", "path_ids": [], "parent_id": None},
        "tech": {"_id": "tech", "path_ids": ["root"], "parent_id": "root"},
        "child": {"_id": "child", "path_ids": ["root", "tech"], "parent_id": "tech"},
    }
    assert directory_scope_ids("child", rows) == {"root", "tech", "child"}
