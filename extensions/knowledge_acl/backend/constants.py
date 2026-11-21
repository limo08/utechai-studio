"""Shared constants for the UTECH enterprise knowledge ACL extension."""

from __future__ import annotations

from typing import Any

BINDINGS_COLLECTION = "knowledge_acl_bindings"
SETTINGS_COLLECTION = "knowledge_acl_settings"
FIELD_POLICIES_COLLECTION = "knowledge_acl_field_policies"
AUDIT_COLLECTION = "knowledge_acl_audit_logs"

DIRECTORY_COLLECTION = "knowledge_directories"
DOCUMENT_COLLECTION = "knowledge_documents"
ORG_UNIT_COLLECTION = "org_units"
END_USER_COLLECTION = "end_users"
END_USER_ORG_COLLECTION = "end_user_org_relations"
END_USER_ROLE_COLLECTION = "end_user_position_roles"
POSITION_ROLE_COLLECTION = "position_roles"
ADMIN_ACCOUNT_COLLECTION = "admin_accounts"

RESOURCE_DIRECTORY = "directory"
RESOURCE_DOCUMENT = "document"
RESOURCE_ALL = "all"
RESOURCE_TYPES = (RESOURCE_DIRECTORY, RESOURCE_DOCUMENT)

SUBJECT_EVERYONE = "everyone"
SUBJECT_USER = "user"
SUBJECT_DEPARTMENT = "department"
SUBJECT_ROLE = "role"
SUBJECT_ADMIN = "admin"
SUBJECT_ADMIN_ROLE = "admin_role"
SUBJECT_TYPES = (
    SUBJECT_EVERYONE,
    SUBJECT_USER,
    SUBJECT_DEPARTMENT,
    SUBJECT_ROLE,
    SUBJECT_ADMIN,
    SUBJECT_ADMIN_ROLE,
)

PERMISSION_VIEW = "view"
PERMISSION_DOWNLOAD = "download"
PERMISSION_MANAGE = "manage"
PERMISSIONS = (PERMISSION_VIEW, PERMISSION_DOWNLOAD, PERMISSION_MANAGE)
PERMISSION_RANK = {
    PERMISSION_VIEW: 1,
    PERMISSION_DOWNLOAD: 2,
    PERMISSION_MANAGE: 3,
}
ACTION_ALIASES = {"read": PERMISSION_VIEW, "download": PERMISSION_DOWNLOAD}

EFFECT_ALLOW = "allow"
EFFECT_DENY = "deny"
EFFECTS = (EFFECT_ALLOW, EFFECT_DENY)

DEFAULT_SUPERUSER_SYSTEM_KEYS = ("full_access_admin", "super_admin")

DEFAULT_SETTINGS: dict[str, Any] = {
    "default_effect": EFFECT_ALLOW,
    "admin_full_access": True,
    "superuser_role_ids": [],
    "superuser_role_system_keys": list(DEFAULT_SUPERUSER_SYSTEM_KEYS),
    "masking_enabled": True,
}


def normalize_action(action: str | None) -> str:
    value = str(action or PERMISSION_VIEW).strip().lower()
    return ACTION_ALIASES.get(value, value if value in PERMISSIONS else PERMISSION_VIEW)
