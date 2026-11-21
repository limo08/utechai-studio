"""PyMongo-based ACL data access for document-parser."""

from __future__ import annotations

from typing import Any, Iterable

from .constants import (
    ADMIN_ACCOUNT_COLLECTION,
    BINDINGS_COLLECTION,
    DIRECTORY_COLLECTION,
    DOCUMENT_COLLECTION,
    END_USER_COLLECTION,
    END_USER_ORG_COLLECTION,
    END_USER_ROLE_COLLECTION,
    FIELD_POLICIES_COLLECTION,
    ORG_UNIT_COLLECTION,
    POSITION_ROLE_COLLECTION,
    SETTINGS_COLLECTION,
)
from .engine import merge_settings
from .store_common import as_id, id_variants, id_variants_for
from .subjects import KnowledgeSubject, build_subject


def _db():
    from app.core.db import get_db

    return get_db()


def load_settings(main_id: str) -> dict[str, Any]:
    doc = _db()[SETTINGS_COLLECTION].find_one({"_id": str(main_id)})
    return merge_settings(doc)


def resolve_subject(main_id: str, user_id: str) -> KnowledgeSubject:
    db = _db()
    settings = load_settings(main_id)
    user_id_text = str(user_id or "")
    if not user_id_text:
        return build_subject(main_id=main_id, user_id="", settings=settings)

    admin = db[ADMIN_ACCOUNT_COLLECTION].find_one({
        "main_id": main_id,
        "status": "active",
        "_id": {"$in": id_variants(user_id_text)},
    })
    if admin is None:
        admin = db[ADMIN_ACCOUNT_COLLECTION].find_one({
            "main_id": main_id,
            "status": "active",
            "username": user_id_text,
        })
    if admin is not None:
        return build_subject(
            main_id=main_id,
            user_id=user_id_text,
            admin_ids={as_id(admin.get("_id")), str(admin.get("username") or "")},
            admin_roles={str(admin.get("role_name") or ""), str(admin.get("group_code") or "")},
            is_admin=True,
            settings=settings,
        )

    user = db[END_USER_COLLECTION].find_one({
        "main_id": main_id,
        "_id": {"$in": id_variants(user_id_text)},
    })
    if user is None:
        return build_subject(main_id=main_id, user_id=user_id_text, settings=settings)

    direct_org_ids = {str(user.get("primary_org_id") or "")}
    for relation in db[END_USER_ORG_COLLECTION].find({
        "main_id": main_id,
        "user_id": {"$in": id_variants(user_id_text)},
    }):
        direct_org_ids.add(str(relation.get("org_id") or ""))
    direct_org_ids.discard("")

    department_ids = set(direct_org_ids)
    if direct_org_ids:
        rows = list(db[ORG_UNIT_COLLECTION].find({
            "main_id": main_id,
            "_id": {"$in": id_variants_for(direct_org_ids)},
        }))
        by_id = {as_id(row.get("_id")): row for row in rows}
        for org_id in direct_org_ids:
            row = by_id.get(org_id) or {}
            for item in row.get("path_ids") or []:
                department_ids.add(str(item or ""))
            parent_id = str(row.get("parent_id") or "")
            seen: set[str] = set()
            while parent_id and parent_id not in seen:
                seen.add(parent_id)
                department_ids.add(parent_id)
                parent_id = str((by_id.get(parent_id) or {}).get("parent_id") or "")
    department_ids.discard("")

    role_links = list(db[END_USER_ROLE_COLLECTION].find({
        "main_id": main_id,
        "user_id": {"$in": id_variants(user_id_text)},
    }))
    role_ids = {str(link.get("role_id") or "") for link in role_links}
    role_ids.discard("")
    role_system_keys: set[str] = set()
    if role_ids:
        for row in db[POSITION_ROLE_COLLECTION].find({
            "main_id": main_id,
            "_id": {"$in": sorted(role_ids)},
        }):
            key = str(row.get("system_key") or "")
            if key:
                role_system_keys.add(key)

    return build_subject(
        main_id=main_id,
        user_id=user_id_text,
        user_ids={as_id(user.get("_id"))},
        department_ids=department_ids,
        role_ids=role_ids,
        role_system_keys=role_system_keys,
        settings=settings,
    )


def fetch_directory_map(
    main_id: str,
    directory_ids: Iterable[str],
) -> dict[str, dict[str, Any]]:
    db = _db()
    pending = {str(item) for item in directory_ids if str(item or "")}
    if not pending:
        return {}
    result: dict[str, dict[str, Any]] = {}
    while pending:
        rows = list(db[DIRECTORY_COLLECTION].find(
            {"main_id": main_id, "_id": {"$in": sorted(pending)}},
            {"_id": 1, "name": 1, "path_ids": 1, "parent_id": 1},
        ))
        next_ids: set[str] = set()
        for row in rows:
            row_id = as_id(row.get("_id"))
            result[row_id] = row
            for item in row.get("path_ids") or []:
                text = str(item or "")
                if text and text not in result:
                    next_ids.add(text)
            parent_id = str(row.get("parent_id") or "")
            if parent_id and parent_id not in result:
                next_ids.add(parent_id)
        pending = {item for item in next_ids if item not in result}
    return result


def fetch_all_directories(main_id: str) -> dict[str, dict[str, Any]]:
    db = _db()
    rows = list(db[DIRECTORY_COLLECTION].find(
        {"main_id": main_id},
        {"_id": 1, "name": 1, "path_ids": 1, "parent_id": 1},
    ))
    return {as_id(row.get("_id")): row for row in rows}


def fetch_documents(
    main_id: str,
    document_ids: Iterable[str],
) -> dict[str, dict[str, Any]]:
    ids = {str(item) for item in document_ids if str(item or "")}
    if not ids:
        return {}
    rows = list(_db()[DOCUMENT_COLLECTION].find(
        {"main_id": main_id, "_id": {"$in": sorted(ids)}},
        {
            "_id": 1,
            "scope": 1,
            "knowledge_base_id": 1,
            "name": 1,
            "original_filename": 1,
        },
    ))
    return {as_id(row.get("_id")): row for row in rows}


def fetch_bindings(
    main_id: str,
    resource_ids: Iterable[str] | None = None,
) -> list[dict[str, Any]]:
    query: dict[str, Any] = {"main_id": main_id, "deleted_at": None}
    if resource_ids is not None:
        ids = {str(item) for item in resource_ids if str(item or "")}
        if not ids:
            return []
        query["resource_id"] = {"$in": sorted(ids)}
    return list(_db()[BINDINGS_COLLECTION].find(query))


def fetch_field_policies(main_id: str) -> list[dict[str, Any]]:
    return list(_db()[FIELD_POLICIES_COLLECTION].find(
        {"main_id": main_id, "enabled": True, "deleted_at": None}
    ))
