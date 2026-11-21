"""Management operations for the enterprise knowledge ACL."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping

from .constants import (
    BINDINGS_COLLECTION,
    EFFECTS,
    EFFECT_ALLOW,
    FIELD_POLICIES_COLLECTION,
    PERMISSIONS,
    RESOURCE_DIRECTORY,
    RESOURCE_DOCUMENT,
    RESOURCE_TYPES,
    SETTINGS_COLLECTION,
    SUBJECT_ADMIN,
    SUBJECT_ADMIN_ROLE,
    SUBJECT_DEPARTMENT,
    SUBJECT_EVERYONE,
    SUBJECT_ROLE,
    SUBJECT_TYPES,
    SUBJECT_USER,
    normalize_action,
)
from .engine import directory_scope_ids, evaluate_resource, merge_settings
from .store_async import (
    ensure_indexes as ensure_acl_indexes,
    fetch_bindings,
    fetch_directory_map,
    fetch_documents,
    load_settings,
    resolve_subject,
    write_audit,
)
from .subjects import KnowledgeSubject, build_subject
from .store_common import as_id, direct_binding_key, id_variants


class ResourceNotFound(LookupError):
    pass


class DuplicateBinding(ValueError):
    pass


class InvalidRule(ValueError):
    pass


def _db():
    from app.core.db import get_db

    return get_db()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _clean(value: Any) -> str:
    return str(value or "").strip()


def _normalize_effect(value: Any) -> str:
    effect = _clean(value).lower() or EFFECT_ALLOW
    if effect not in EFFECTS:
        raise InvalidRule(f"unsupported effect: {effect}")
    return effect


def _normalize_permission(value: Any) -> str:
    permission = normalize_action(_clean(value))
    if permission not in PERMISSIONS:
        raise InvalidRule(f"unsupported permission: {value}")
    return permission


def _normalize_subject(subject_type: Any, subject_id: Any) -> tuple[str, str]:
    normalized_type = _clean(subject_type)
    if normalized_type not in SUBJECT_TYPES:
        raise InvalidRule(f"unsupported subject type: {subject_type}")
    normalized_id = _clean(subject_id)
    if normalized_type != SUBJECT_EVERYONE and not normalized_id:
        raise InvalidRule("subject_id is required")
    return normalized_type, normalized_id


def _serialize_binding(binding: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "id": as_id(binding.get("_id")),
        "resourceType": _clean(binding.get("resource_type")),
        "resourceId": _clean(binding.get("resource_id")),
        "subjectType": _clean(binding.get("subject_type")),
        "subjectId": _clean(binding.get("subject_id")),
        "permission": _clean(binding.get("permission")),
        "effect": _clean(binding.get("effect")),
        "createdAt": binding.get("created_at"),
        "createdBy": _clean(binding.get("created_by")),
        "updatedAt": binding.get("updated_at"),
        "updatedBy": _clean(binding.get("updated_by")),
        "inherited": bool(binding.get("__inherited")),
        "sourceResourceId": _clean(binding.get("resource_id")),
        "sourceResourceName": _clean(binding.get("__source_name")),
    }


def _settings_payload(values: Mapping[str, Any]) -> dict[str, Any]:
    settings = merge_settings(values)
    return {
        "defaultEffect": _clean(settings.get("default_effect")) or "allow",
        "adminFullAccess": bool(settings.get("admin_full_access", True)),
        "superuserRoleIds": [str(item) for item in settings.get("superuser_role_ids") or []],
        "superuserRoleSystemKeys": [
            str(item) for item in settings.get("superuser_role_system_keys") or []
        ],
        "maskingEnabled": bool(settings.get("masking_enabled", True)),
    }


async def get_settings(main_id: str) -> dict[str, Any]:
    return _settings_payload(await load_settings(main_id))


async def update_settings(
    main_id: str,
    payload: Mapping[str, Any],
    *,
    actor: str,
) -> dict[str, Any]:
    current = await load_settings(main_id)
    updates: dict[str, Any] = {}
    if "defaultEffect" in payload:
        effect = _clean(payload.get("defaultEffect")).lower()
        if effect not in EFFECTS:
            raise InvalidRule(f"unsupported default effect: {payload.get('defaultEffect')}")
        updates["default_effect"] = effect
    if "adminFullAccess" in payload:
        updates["admin_full_access"] = bool(payload.get("adminFullAccess"))
    if "superuserRoleIds" in payload:
        updates["superuser_role_ids"] = [
            _clean(item) for item in payload.get("superuserRoleIds") or [] if _clean(item)
        ]
    if "superuserRoleSystemKeys" in payload:
        updates["superuser_role_system_keys"] = [
            _clean(item)
            for item in payload.get("superuserRoleSystemKeys") or []
            if _clean(item)
        ]
    if "maskingEnabled" in payload:
        updates["masking_enabled"] = bool(payload.get("maskingEnabled"))
    updates["updated_at"] = _now()
    updates["updated_by"] = actor
    await _db()[SETTINGS_COLLECTION].update_one(
        {"_id": str(main_id)},
        {"$set": updates, "$setOnInsert": {"main_id": str(main_id)}},
        upsert=True,
    )
    updated = {**current, **updates}
    await write_audit(
        main_id=main_id,
        actor=actor,
        action="settings.update",
        detail={"changes": {key: value for key, value in updates.items() if key != "updated_at"}},
    )
    return _settings_payload(updated)


async def _resource_context(
    main_id: str,
    resource_type: str,
    resource_id: str,
) -> dict[str, Any]:
    resource_type = _clean(resource_type)
    resource_id = _clean(resource_id)
    if resource_type not in RESOURCE_TYPES or not resource_id:
        raise InvalidRule("resource_type and resource_id are required")
    directory_map: dict[str, dict[str, Any]] = {}
    document: dict[str, Any] | None = None
    directory_id = ""
    if resource_type == RESOURCE_DOCUMENT:
        documents = await fetch_documents(main_id, {resource_id})
        document = documents.get(resource_id)
        if document is None:
            raise ResourceNotFound(resource_id)
        directory_id = as_id(document.get("knowledge_base_id"))
    else:
        directory_map = await fetch_directory_map(main_id, {resource_id})
        if resource_id not in directory_map:
            raise ResourceNotFound(resource_id)
        directory_id = resource_id
    if directory_id:
        directory_map.update(await fetch_directory_map(main_id, {directory_id}))
    scopes = directory_scope_ids(directory_id, directory_map)
    resource_ids = {resource_id, *scopes}
    return {
        "resourceType": resource_type,
        "resourceId": resource_id,
        "document": document,
        "directoryId": directory_id,
        "directoryMap": directory_map,
        "scopeIds": scopes,
        "resourceIds": resource_ids,
    }


def _is_inherited(
    binding: Mapping[str, Any],
    *,
    resource_type: str,
    resource_id: str,
) -> bool:
    return not (
        _clean(binding.get("resource_type")) == resource_type
        and _clean(binding.get("resource_id")) == resource_id
    )


async def list_bindings(
    main_id: str,
    *,
    resource_type: str,
    resource_id: str,
    include_inherited: bool = True,
) -> list[dict[str, Any]]:
    context = await _resource_context(main_id, resource_type, resource_id)
    resource_ids = context["resourceIds"] if include_inherited else {context["resourceId"]}
    bindings = await fetch_bindings(main_id, resource_ids)
    directory_map = context["directoryMap"]
    document = context.get("document") or {}
    document_name = _clean(document.get("name") or document.get("original_filename"))
    output: list[dict[str, Any]] = []
    for binding in bindings:
        inherited = _is_inherited(
            binding,
            resource_type=context["resourceType"],
            resource_id=context["resourceId"],
        )
        source_id = _clean(binding.get("resource_id"))
        if _clean(binding.get("resource_type")) == RESOURCE_DIRECTORY:
            source_name = _clean((directory_map.get(source_id) or {}).get("name"))
        else:
            source_name = document_name
        output.append(_serialize_binding({
            **binding,
            "__inherited": inherited,
            "__source_name": source_name,
        }))
    output.sort(key=lambda item: (item["inherited"], item["resourceType"], item["subjectType"], item["subjectId"]))
    return output


async def create_binding(
    main_id: str,
    payload: Mapping[str, Any],
    *,
    actor: str,
) -> dict[str, Any]:
    context = await _resource_context(
        main_id,
        _clean(payload.get("resourceType")),
        _clean(payload.get("resourceId")),
    )
    subject_type, subject_id = _normalize_subject(
        payload.get("subjectType"), payload.get("subjectId"),
    )
    permission = _normalize_permission(payload.get("permission"))
    effect = _normalize_effect(payload.get("effect"))
    candidate = {
        "resource_type": context["resourceType"],
        "resource_id": context["resourceId"],
        "subject_type": subject_type,
        "subject_id": subject_id,
        "permission": permission,
        "effect": effect,
    }
    existing = await fetch_bindings(main_id, {context["resourceId"]})
    for binding in existing:
        if (
            direct_binding_key(binding) == direct_binding_key(candidate)
            and _clean(binding.get("resource_id")) == context["resourceId"]
        ):
            raise DuplicateBinding("binding already exists")
    now = _now()
    binding_id = uuid.uuid4().hex
    document = {
        "_id": binding_id,
        "main_id": str(main_id),
        **candidate,
        "created_at": now,
        "created_by": actor,
        "updated_at": now,
        "updated_by": actor,
        "deleted_at": None,
    }
    await _db()[BINDINGS_COLLECTION].insert_one(document)
    await write_audit(
        main_id=main_id,
        actor=actor,
        action="binding.create",
        resource_type=context["resourceType"],
        resource_id=context["resourceId"],
        detail={**candidate, "binding_id": binding_id},
    )
    return _serialize_binding(document)


async def update_binding(
    main_id: str,
    binding_id: str,
    payload: Mapping[str, Any],
    *,
    actor: str,
) -> dict[str, Any]:
    db = _db()
    binding = await db[BINDINGS_COLLECTION].find_one({
        "_id": _clean(binding_id),
        "main_id": str(main_id),
        "deleted_at": None,
    })
    if binding is None:
        raise ResourceNotFound(binding_id)
    updates: dict[str, Any] = {}
    if "subjectType" in payload or "subjectId" in payload:
        subject_type, subject_id = _normalize_subject(
            payload.get("subjectType", binding.get("subject_type")),
            payload.get("subjectId", binding.get("subject_id")),
        )
        updates["subject_type"] = subject_type
        updates["subject_id"] = subject_id
    if "permission" in payload:
        updates["permission"] = _normalize_permission(payload.get("permission"))
    if "effect" in payload:
        updates["effect"] = _normalize_effect(payload.get("effect"))
    if not updates:
        return _serialize_binding(binding)
    updates["updated_at"] = _now()
    updates["updated_by"] = actor
    await db[BINDINGS_COLLECTION].update_one({"_id": binding["_id"]}, {"$set": updates})
    await write_audit(
        main_id=main_id,
        actor=actor,
        action="binding.update",
        resource_type=_clean(binding.get("resource_type")),
        resource_id=_clean(binding.get("resource_id")),
        detail={"binding_id": _clean(binding.get("_id")), "changes": updates},
    )
    return _serialize_binding({**binding, **updates})


async def delete_binding(
    main_id: str,
    binding_id: str,
    *,
    actor: str,
) -> dict[str, bool]:
    db = _db()
    binding = await db[BINDINGS_COLLECTION].find_one({
        "_id": _clean(binding_id),
        "main_id": str(main_id),
        "deleted_at": None,
    })
    if binding is None:
        raise ResourceNotFound(binding_id)
    now = _now()
    await db[BINDINGS_COLLECTION].update_one(
        {"_id": binding["_id"]},
        {"$set": {"deleted_at": now, "updated_at": now, "updated_by": actor}},
    )
    await write_audit(
        main_id=main_id,
        actor=actor,
        action="binding.delete",
        resource_type=_clean(binding.get("resource_type")),
        resource_id=_clean(binding.get("resource_id")),
        detail={"binding_id": _clean(binding.get("_id"))},
    )
    return {"success": True}


async def list_subjects(main_id: str, *, keyword: str = "", limit: int = 500) -> dict[str, Any]:
    db = _db()
    keyword = _clean(keyword)
    limit = max(1, min(int(limit or 500), 2000))

    departments = await db["org_units"].find(
        {"main_id": main_id, "status": "active"},
        {"_id": 1, "name": 1, "path_names": 1, "parent_id": 1},
    ).to_list(length=5000)
    roles = await db["position_roles"].find(
        {"main_id": main_id, "status": "active"},
        {"_id": 1, "name": 1, "description": 1, "system_key": 1},
    ).to_list(length=2000)
    users_query: dict[str, Any] = {"main_id": main_id, "status": "active"}
    if keyword:
        users_query["$or"] = [
            {"name": {"$regex": re.escape(keyword), "$options": "i"}},
            {"login_name": {"$regex": re.escape(keyword), "$options": "i"}},
            {"email": {"$regex": re.escape(keyword), "$options": "i"}},
        ]
    users = await db["end_users"].find(
        users_query,
        {"_id": 1, "name": 1, "login_name": 1, "email": 1, "org_name": 1},
    ).sort("created_at", 1).to_list(length=limit)
    admin_roles = await db["admin_accounts"].distinct(
        "role_name", {"main_id": main_id, "status": "active"},
    )
    return {
        "departments": [
            {
                "id": as_id(row.get("_id")),
                "name": _clean(row.get("name")),
                "pathNames": [str(item) for item in row.get("path_names") or []],
                "parentId": as_id(row.get("parent_id")),
            }
            for row in departments
        ],
        "roles": [
            {
                "id": as_id(row.get("_id")),
                "name": _clean(row.get("name")),
                "description": _clean(row.get("description")),
                "systemKey": _clean(row.get("system_key")),
            }
            for row in roles
        ],
        "users": [
            {
                "id": as_id(row.get("_id")),
                "name": _clean(row.get("name")),
                "loginName": _clean(row.get("login_name")),
                "email": _clean(row.get("email")),
                "orgName": _clean(row.get("org_name")),
            }
            for row in users
        ],
        "adminRoles": [_clean(item) for item in admin_roles if _clean(item)],
    }


def _preview_subject(
    main_id: str,
    subject_type: str,
    subject_id: str,
    settings: dict[str, Any],
) -> KnowledgeSubject:
    subject_type, subject_id = _normalize_subject(subject_type, subject_id)
    base = build_subject(main_id=main_id, user_id="", settings=settings)
    if subject_type == SUBJECT_EVERYONE:
        return base
    if subject_type == SUBJECT_USER:
        return base.with_target(SUBJECT_USER, subject_id)
    if subject_type == SUBJECT_DEPARTMENT:
        return base.with_target(SUBJECT_DEPARTMENT, subject_id)
    if subject_type == SUBJECT_ROLE:
        return base.with_target(SUBJECT_ROLE, subject_id)
    if subject_type == SUBJECT_ADMIN:
        return base.with_target(SUBJECT_ADMIN, subject_id)
    return base.with_target(SUBJECT_ADMIN_ROLE, subject_id)


async def effective_permission(
    main_id: str,
    payload: Mapping[str, Any],
) -> dict[str, Any]:
    resource_type = _clean(payload.get("resourceType"))
    resource_id = _clean(payload.get("resourceId"))
    context = await _resource_context(main_id, resource_type, resource_id)
    settings = await load_settings(main_id)
    subject_type = _clean(payload.get("subjectType"))
    subject_id = _clean(payload.get("subjectId"))
    if subject_type == SUBJECT_USER and subject_id:
        subject = await resolve_subject(main_id, subject_id)
        if not subject.user_ids and not subject.is_admin:
            subject = _preview_subject(main_id, subject_type, subject_id, settings)
    else:
        subject = _preview_subject(main_id, subject_type, subject_id, settings)
    action = _normalize_permission(payload.get("action") or "view")
    bindings = await fetch_bindings(main_id, context["resourceIds"])
    decision = evaluate_resource(
        subject=subject,
        bindings=bindings,
        settings=settings,
        action=action,
        document_id=context["resourceId"] if resource_type == RESOURCE_DOCUMENT else "",
        directory_ids=context["scopeIds"],
    )
    relevant: list[dict[str, Any]] = []
    directory_map = context["directoryMap"]
    for binding in bindings:
        relevant.append(_serialize_binding({
            **binding,
            "__inherited": _is_inherited(
                binding,
                resource_type=resource_type,
                resource_id=resource_id,
            ),
            "__source_name": _clean(
                (directory_map.get(_clean(binding.get("resource_id"))) or {}).get("name")
            ),
        }))
    return {
        "resourceType": resource_type,
        "resourceId": resource_id,
        "subjectType": subject_type,
        "subjectId": subject_id,
        "action": action,
        "allowed": decision.allowed,
        "protected": decision.protected,
        "reason": decision.reason,
        "matchedBindingIds": [
            as_id(item.get("_id")) for item in decision.matched_bindings
        ],
        "bindings": relevant,
    }


def _validate_patterns(patterns: Iterable[Any]) -> list[dict[str, str]]:
    output: list[dict[str, str]] = []
    for item in patterns or ():
        if isinstance(item, dict):
            name = _clean(item.get("name"))
            expression = _clean(item.get("regex") or item.get("pattern"))
        else:
            name, expression = "", _clean(item)
        if not expression:
            continue
        try:
            re.compile(expression)
        except re.error as exc:
            raise InvalidRule(f"invalid regex: {expression}") from exc
        output.append({"name": name, "regex": expression})
    if not output:
        raise InvalidRule("at least one valid regex pattern is required")
    return output


def _validate_visible_to(values: Iterable[Any]) -> list[dict[str, str]]:
    output: list[dict[str, str]] = []
    for item in values or ():
        if not isinstance(item, dict):
            continue
        subject_type, subject_id = _normalize_subject(
            item.get("subjectType"), item.get("subjectId"),
        )
        output.append({"subject_type": subject_type, "subject_id": subject_id})
    return output


def _serialize_field_policy(policy: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "id": as_id(policy.get("_id")),
        "name": _clean(policy.get("name")),
        "enabled": bool(policy.get("enabled", True)),
        "resourceType": _clean(policy.get("resource_type") or "all"),
        "resourceId": _clean(policy.get("resource_id")),
        "patterns": list(policy.get("patterns") or []),
        "replacement": _clean(policy.get("replacement")) or "[已脱敏]",
        "visibleTo": [
            {
                "subjectType": _clean(item.get("subject_type")),
                "subjectId": _clean(item.get("subject_id")),
            }
            for item in policy.get("visible_to") or []
            if isinstance(item, dict)
        ],
        "createdAt": policy.get("created_at"),
        "updatedAt": policy.get("updated_at"),
    }


async def list_field_policies(main_id: str) -> list[dict[str, Any]]:
    rows = await _db()[FIELD_POLICIES_COLLECTION].find(
        {"main_id": str(main_id), "deleted_at": None}
    ).to_list(length=2000)
    return [_serialize_field_policy(row) for row in rows]


async def create_field_policy(
    main_id: str,
    payload: Mapping[str, Any],
    *,
    actor: str,
) -> dict[str, Any]:
    name = _clean(payload.get("name"))
    if not name:
        raise InvalidRule("policy name is required")
    resource_type = _clean(payload.get("resourceType") or "all")
    if resource_type not in ("all", RESOURCE_DIRECTORY, RESOURCE_DOCUMENT):
        raise InvalidRule(f"unsupported resource type: {resource_type}")
    resource_id = _clean(payload.get("resourceId"))
    if resource_type != "all" and not resource_id:
        raise InvalidRule("resource_id is required")
    patterns = _validate_patterns(payload.get("patterns"))
    visible_to = _validate_visible_to(payload.get("visibleTo"))
    now = _now()
    policy_id = uuid.uuid4().hex
    document = {
        "_id": policy_id,
        "main_id": str(main_id),
        "name": name,
        "enabled": bool(payload.get("enabled", True)),
        "resource_type": resource_type,
        "resource_id": resource_id,
        "patterns": patterns,
        "replacement": _clean(payload.get("replacement")) or "[已脱敏]",
        "visible_to": visible_to,
        "created_at": now,
        "created_by": actor,
        "updated_at": now,
        "updated_by": actor,
        "deleted_at": None,
    }
    await _db()[FIELD_POLICIES_COLLECTION].insert_one(document)
    await write_audit(
        main_id=main_id,
        actor=actor,
        action="field_policy.create",
        resource_type=resource_type,
        resource_id=resource_id,
        detail={"policy_id": policy_id, "name": name},
    )
    return _serialize_field_policy(document)


async def update_field_policy(
    main_id: str,
    policy_id: str,
    payload: Mapping[str, Any],
    *,
    actor: str,
) -> dict[str, Any]:
    db = _db()
    policy = await db[FIELD_POLICIES_COLLECTION].find_one({
        "_id": _clean(policy_id),
        "main_id": str(main_id),
        "deleted_at": None,
    })
    if policy is None:
        raise ResourceNotFound(policy_id)
    updates: dict[str, Any] = {}
    if "name" in payload:
        name = _clean(payload.get("name"))
        if not name:
            raise InvalidRule("policy name is required")
        updates["name"] = name
    if "enabled" in payload:
        updates["enabled"] = bool(payload.get("enabled"))
    if "resourceType" in payload:
        resource_type = _clean(payload.get("resourceType"))
        if resource_type not in ("all", RESOURCE_DIRECTORY, RESOURCE_DOCUMENT):
            raise InvalidRule(f"unsupported resource type: {resource_type}")
        updates["resource_type"] = resource_type
    if "resourceId" in payload:
        updates["resource_id"] = _clean(payload.get("resourceId"))
    if "patterns" in payload:
        updates["patterns"] = _validate_patterns(payload.get("patterns"))
    if "replacement" in payload:
        updates["replacement"] = _clean(payload.get("replacement")) or "[已脱敏]"
    if "visibleTo" in payload:
        updates["visible_to"] = _validate_visible_to(payload.get("visibleTo"))
    if not updates:
        return _serialize_field_policy(policy)
    updates["updated_at"] = _now()
    updates["updated_by"] = actor
    await db[FIELD_POLICIES_COLLECTION].update_one({"_id": policy["_id"]}, {"$set": updates})
    await write_audit(
        main_id=main_id,
        actor=actor,
        action="field_policy.update",
        detail={"policy_id": _clean(policy.get("_id")), "changes": updates},
    )
    return _serialize_field_policy({**policy, **updates})


async def delete_field_policy(
    main_id: str,
    policy_id: str,
    *,
    actor: str,
) -> dict[str, bool]:
    db = _db()
    policy = await db[FIELD_POLICIES_COLLECTION].find_one({
        "_id": _clean(policy_id),
        "main_id": str(main_id),
        "deleted_at": None,
    })
    if policy is None:
        raise ResourceNotFound(policy_id)
    now = _now()
    await db[FIELD_POLICIES_COLLECTION].update_one(
        {"_id": policy["_id"]},
        {"$set": {"deleted_at": now, "updated_at": now, "updated_by": actor}},
    )
    await write_audit(
        main_id=main_id,
        actor=actor,
        action="field_policy.delete",
        detail={"policy_id": _clean(policy.get("_id"))},
    )
    return {"success": True}


async def ensure_indexes() -> None:
    await ensure_acl_indexes()
