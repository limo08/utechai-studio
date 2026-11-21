"""Core extension boundary for knowledge document access control.

The Community Edition has no fine-grained knowledge ACL. Every request that
already passed tenant scoping (``main_id``) is allowed, which preserves the
existing behaviour. Enterprise distributions install a policy through
``UTECH_ADMIN_PRODUCT_EXTENSION_MODULE`` and set
``AdminProductExtension.knowledge_access_policy``.

Policy contract
---------------

Required (same names as the chat-api contract)::

    async def require_view(*, main_id: str, user_id: str, document_id: str) -> None

Optional::

    async def filter_visible_documents(
        *, main_id: str, user_id: str, documents: Sequence[dict],
    ) -> Iterable[str] | Iterable[dict]
    async def apply_document_query(
        query: dict, *, main_id: str, user_id: str, action: str,
    ) -> dict
    async def can_download(
        *, main_id: str, user_id: str, document_id: str,
    ) -> bool
    async def require_manage(
        *, main_id: str, user_id: str, document_id: str,
    ) -> None
    async def filter_visible_directories(
        *, main_id: str, user_id: str, directories: Sequence[dict],
    ) -> Iterable[str]
    async def require_directory_manage(
        *, main_id: str, user_id: str, directory_id: str,
    ) -> None

``apply_document_query`` should return a Mongo query fragment that is ANDed
with the caller's tenant query. It is the scalable path: listing, counting and
statistics stay database-side. When it is absent, the core falls back to
scanning document ids and applying ``filter_visible_documents`` (or per-document
``require_view``) in batches. Policies that serve large tenants should
implement ``apply_document_query``.

Set ``KNOWLEDGE_ACL_REQUIRED=true`` in production to fail startup when no policy
is configured. This prevents an accidental silent fallback to open access.
"""

from __future__ import annotations

import inspect
import os
from typing import Any, Sequence

from fastapi import HTTPException, status

from app.core.db import get_db
from app.product.extensions import get_admin_product_extension

DOCUMENT_COLLECTION = "knowledge_documents"
_SCAN_BATCH_SIZE = 200
_DOCUMENT_SCOPE_PROJECTION = {
    "_id": 1,
    "scope": 1,
    "owner_user_id": 1,
    "knowledge_base_id": 1,
    "visibility": 1,
}


def knowledge_acl_required() -> bool:
    value = str(os.getenv("KNOWLEDGE_ACL_REQUIRED", "")).strip().lower()
    return value in {"1", "true", "yes", "on"}


def knowledge_access_policy() -> Any | None:
    return getattr(get_admin_product_extension(), "knowledge_access_policy", None)


def require_configured_policy() -> None:
    """Fail closed when an operator explicitly requires ACL enforcement."""
    if knowledge_acl_required() and knowledge_access_policy() is None:
        raise RuntimeError(
            "KNOWLEDGE_ACL_REQUIRED is enabled but no admin knowledge access "
            "policy is configured. Set UTECH_ADMIN_PRODUCT_EXTENSION_MODULE to "
            "a distribution that provides AdminProductExtension.knowledge_access_policy."
        )


def main_id_of(current_user: dict[str, Any]) -> str:
    return str(current_user.get("main_id") or "default")


def subject_user_id(current_user: dict[str, Any]) -> str:
    raw = current_user.get("_id")
    if raw is None:
        raw = (
            current_user.get("id")
            or current_user.get("user_id")
            or current_user.get("username")
        )
    return str(raw or "")


def _forbidden() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="knowledge_forbidden",
    )


async def _maybe_await(value: Any) -> Any:
    if inspect.isawaitable(value):
        return await value
    return value


async def _call_policy(policy: Any, method_name: str, **kwargs: Any) -> Any:
    method = getattr(policy, method_name, None)
    if not callable(method):
        return None
    try:
        return await _maybe_await(method(**kwargs))
    except (PermissionError, LookupError) as exc:
        # The caller has already resolved the tenant-scoped resource. Do not
        # disclose whether it exists when the policy denies or looks it up.
        raise _forbidden() from exc


def _allowed_ids(result: Any) -> set[str] | None:
    if result is None:
        return None
    try:
        items = list(result)
    except TypeError:
        items = [result]
    ids: set[str] = set()
    for item in items:
        if isinstance(item, dict):
            value = item.get("_id") or item.get("id")
        else:
            value = item
        text = str(value or "")
        if text:
            ids.add(text)
    return ids


async def require_document_access(
    current_user: dict[str, Any],
    document_id: str,
    *,
    action: str = "view",
) -> None:
    """Raise 403 when the policy denies ``action`` for ``document_id``."""
    policy = knowledge_access_policy()
    if policy is None:
        return
    main_id = main_id_of(current_user)
    user_id = subject_user_id(current_user)
    if action == "manage" and callable(getattr(policy, "require_manage", None)):
        await _call_policy(
            policy,
            "require_manage",
            main_id=main_id,
            user_id=user_id,
            document_id=str(document_id),
        )
        return
    await _call_policy(
        policy,
        "require_view",
        main_id=main_id,
        user_id=user_id,
        document_id=str(document_id),
    )


async def can_download_document(
    current_user: dict[str, Any],
    document_id: str,
) -> bool:
    policy = knowledge_access_policy()
    if policy is None:
        return True
    method = getattr(policy, "can_download", None)
    if not callable(method):
        return True
    try:
        result = await _maybe_await(
            method(
                main_id=main_id_of(current_user),
                user_id=subject_user_id(current_user),
                document_id=str(document_id),
            )
        )
    except (PermissionError, LookupError) as exc:
        raise _forbidden() from exc
    return bool(result)


async def filter_visible_documents(
    current_user: dict[str, Any],
    documents: Sequence[dict[str, Any]],
) -> list[dict[str, Any]]:
    rows = list(documents)
    if not rows:
        return []
    policy = knowledge_access_policy()
    if policy is None:
        return rows

    main_id = main_id_of(current_user)
    user_id = subject_user_id(current_user)
    bulk = getattr(policy, "filter_visible_documents", None)
    if callable(bulk):
        result = await _call_policy(
            policy,
            "filter_visible_documents",
            main_id=main_id,
            user_id=user_id,
            documents=rows,
        )
        allowed = _allowed_ids(result)
        if allowed is not None:
            return [row for row in rows if str(row.get("_id") or "") in allowed]

    visible: list[dict[str, Any]] = []
    for row in rows:
        document_id = str(row.get("_id") or "")
        if not document_id:
            continue
        try:
            await _call_policy(
                policy,
                "require_view",
                main_id=main_id,
                user_id=user_id,
                document_id=document_id,
            )
        except HTTPException:
            continue
        visible.append(row)
    return visible


async def _scan_visible_document_ids(
    current_user: dict[str, Any],
    query: dict[str, Any],
) -> set[str]:
    db = get_db()
    visible: set[str] = set()

    async def collect(batch: list[dict[str, Any]]) -> None:
        allowed = await filter_visible_documents(current_user, batch)
        visible.update(str(item.get("_id") or "") for item in allowed)

    batch: list[dict[str, Any]] = []
    cursor = db[DOCUMENT_COLLECTION].find(query, _DOCUMENT_SCOPE_PROJECTION)
    async for row in cursor:
        batch.append(row)
        if len(batch) >= _SCAN_BATCH_SIZE:
            await collect(batch)
            batch = []
    if batch:
        await collect(batch)
    visible.discard("")
    return visible


async def apply_document_query(
    query: dict[str, Any],
    current_user: dict[str, Any],
    *,
    action: str = "view",
) -> dict[str, Any]:
    """Return a tenant query narrowed by the configured policy."""
    policy = knowledge_access_policy()
    if policy is None:
        return query

    apply = getattr(policy, "apply_document_query", None)
    if callable(apply):
        fragment = await _call_policy(
            policy,
            "apply_document_query",
            query=query,
            main_id=main_id_of(current_user),
            user_id=subject_user_id(current_user),
            action=action,
        )
        if isinstance(fragment, dict) and fragment:
            return {"$and": [query, fragment]}
        return query

    visible_ids = await _scan_visible_document_ids(current_user, query)
    return {"$and": [query, {"_id": {"$in": sorted(visible_ids)}}]}


async def load_visible_document_page(
    *,
    query: dict[str, Any],
    sort: Sequence[tuple[str, int]],
    page: int,
    page_size: int,
    current_user: dict[str, Any],
    action: str = "view",
) -> tuple[int, list[dict[str, Any]]]:
    """Return ``(total, documents)`` for a page after policy filtering."""
    db = get_db()
    scoped = await apply_document_query(query, current_user, action=action)
    total = await db[DOCUMENT_COLLECTION].count_documents(scoped)
    cursor = (
        db[DOCUMENT_COLLECTION]
        .find(scoped)
        .sort(list(sort))
        .skip(max(page - 1, 0) * page_size)
        .limit(page_size)
    )
    documents = [document async for document in cursor]
    # Defense in depth for policies that only implement filtering.
    return total, await filter_visible_documents(current_user, documents)


async def filter_visible_directory_tree(
    current_user: dict[str, Any],
    roots: list[dict[str, Any]],
    directories: Sequence[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Hide directory names that the policy does not permit.

    A policy may implement ``filter_visible_directories`` for explicit
    directory ACL. Without it, directories with no visible documents are
    removed so department folder names do not leak through the tree.
    """
    policy = knowledge_access_policy()
    if policy is None:
        return roots

    method = getattr(policy, "filter_visible_directories", None)
    allowed: set[str] | None = None
    if callable(method):
        result = await _call_policy(
            policy,
            "filter_visible_directories",
            main_id=main_id_of(current_user),
            user_id=subject_user_id(current_user),
            directories=list(directories),
        )
        allowed = _allowed_ids(result)

    def keep(node: dict[str, Any]) -> bool:
        node["children"] = [
            child for child in node.get("children") or [] if keep(child)
        ]
        if allowed is not None:
            return str(node.get("id") or "") in allowed or bool(node["children"])
        return int(node.get("totalDocumentCount") or 0) > 0

    return [root for root in roots if keep(root)]


async def require_directory_manage(
    current_user: dict[str, Any],
    directory_id: str,
) -> None:
    policy = knowledge_access_policy()
    if policy is None:
        return
    method = getattr(policy, "require_directory_manage", None)
    if not callable(method):
        return
    await _call_policy(
        policy,
        "require_directory_manage",
        main_id=main_id_of(current_user),
        user_id=subject_user_id(current_user),
        directory_id=str(directory_id),
    )


async def mask_chunk(
    current_user: dict[str, Any],
    chunk: dict[str, Any],
    *,
    document_id: str = "",
) -> dict[str, Any]:
    """Apply distribution-owned field/chunk redaction when configured."""
    policy = knowledge_access_policy()
    if policy is None:
        return chunk
    method = getattr(policy, "mask_chunk", None)
    if not callable(method):
        return chunk
    try:
        result = await _maybe_await(
            method(
                main_id=main_id_of(current_user),
                user_id=subject_user_id(current_user),
                chunk=chunk,
                document_id=str(document_id or ""),
            )
        )
    except (PermissionError, LookupError):
        return chunk
    return result if isinstance(result, dict) else chunk
