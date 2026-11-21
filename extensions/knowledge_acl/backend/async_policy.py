"""Async knowledge access policy used by admin-api and chat-api."""

from __future__ import annotations

from typing import Any, Iterable, Sequence

from .constants import (
    EFFECT_ALLOW,
    EFFECT_DENY,
    PERMISSION_RANK,
    RESOURCE_DIRECTORY,
    RESOURCE_DOCUMENT,
    normalize_action,
)
from .engine import Decision, directory_scope_ids, evaluate_resource
from .masking import policy_applies_to, redact_candidate, redact_text, subject_may_see
from .store_async import (
    fetch_all_directories,
    fetch_bindings,
    fetch_directory_map,
    fetch_documents,
    fetch_field_policies,
    load_settings,
    resolve_subject,
)
from .store_common import as_id, is_personal_document


def _directory_rows(directories: Sequence[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for row in directories or ():
        if not isinstance(row, dict):
            continue
        row_id = as_id(row.get("_id") or row.get("id"))
        if not row_id:
            continue
        rows[row_id] = {
            **row,
            "_id": row_id,
            "parent_id": row.get("parent_id") or row.get("parentId"),
            "path_ids": list(row.get("path_ids") or []),
        }
    return rows


class AsyncKnowledgeAccessPolicy:
    """Enterprise policy implementing the admin and chat extension contracts."""

    def __init__(self, *, admin_mode: bool = False) -> None:
        self.admin_mode = bool(admin_mode)

    async def _decision_for_document(
        self,
        *,
        main_id: str,
        user_id: str,
        document: dict[str, Any] | None,
        action: str,
    ) -> Decision:
        if not document:
            return Decision(False, True, "document_not_found")
        if is_personal_document(document):
            # Personal knowledge keeps using the core owner/share model.
            return Decision(True, False, "personal_knowledge")
        settings = await load_settings(main_id)
        subject = await resolve_subject(main_id, user_id)
        directory_id = as_id(document.get("knowledge_base_id"))
        directory_map = await fetch_directory_map(main_id, {directory_id} if directory_id else set())
        scopes = directory_scope_ids(directory_id, directory_map)
        document_id = as_id(document.get("_id"))
        bindings = await fetch_bindings(main_id, {document_id, *scopes})
        return evaluate_resource(
            subject=subject,
            bindings=bindings,
            settings=settings,
            action=action,
            document_id=document_id,
            directory_ids=scopes,
        )

    async def _load_document(self, main_id: str, document_id: str) -> dict[str, Any] | None:
        documents = await fetch_documents(main_id, {document_id})
        return documents.get(str(document_id))

    async def require_view(self, *, main_id: str, user_id: str, document_id: str) -> None:
        document = await self._load_document(main_id, document_id)
        decision = await self._decision_for_document(
            main_id=main_id, user_id=user_id, document=document, action="view",
        )
        if not decision.allowed:
            raise PermissionError("knowledge_forbidden")

    async def filter_visible_documents(
        self,
        *,
        main_id: str,
        user_id: str,
        documents: Sequence[dict[str, Any]],
    ) -> list[str]:
        rows = list(documents or ())
        if not rows:
            return []
        organization_rows = [row for row in rows if not is_personal_document(row)]
        personal_ids = {
            as_id(row.get("_id")) for row in rows if is_personal_document(row)
        }
        if not organization_rows:
            return [as_id(row.get("_id")) for row in rows]

        settings = await load_settings(main_id)
        subject = await resolve_subject(main_id, user_id)
        document_ids = {as_id(row.get("_id")) for row in organization_rows}
        directory_ids = {
            as_id(row.get("knowledge_base_id"))
            for row in organization_rows
            if as_id(row.get("knowledge_base_id"))
        }
        directory_map = await fetch_directory_map(main_id, directory_ids)
        scopes_by_document: dict[str, set[str]] = {}
        all_resource_ids: set[str] = set(document_ids)
        for row in organization_rows:
            document_id = as_id(row.get("_id"))
            scope = directory_scope_ids(as_id(row.get("knowledge_base_id")), directory_map)
            scopes_by_document[document_id] = scope
            all_resource_ids.update(scope)
        bindings = await fetch_bindings(main_id, all_resource_ids)

        visible = set(personal_ids)
        for row in organization_rows:
            document_id = as_id(row.get("_id"))
            decision = evaluate_resource(
                subject=subject,
                bindings=bindings,
                settings=settings,
                action="view",
                document_id=document_id,
                directory_ids=scopes_by_document.get(document_id, set()),
            )
            if decision.allowed:
                visible.add(document_id)
        return [as_id(row.get("_id")) for row in rows if as_id(row.get("_id")) in visible]

    async def can_download(self, *, main_id: str, user_id: str, document_id: str) -> bool:
        document = await self._load_document(main_id, document_id)
        decision = await self._decision_for_document(
            main_id=main_id, user_id=user_id, document=document, action="download",
        )
        return decision.allowed

    async def require_manage(self, *, main_id: str, user_id: str, document_id: str) -> None:
        document = await self._load_document(main_id, document_id)
        decision = await self._decision_for_document(
            main_id=main_id, user_id=user_id, document=document, action="manage",
        )
        if not decision.allowed:
            raise PermissionError("knowledge_forbidden")

    async def filter_visible_directories(
        self,
        *,
        main_id: str,
        user_id: str,
        directories: Sequence[dict[str, Any]],
    ) -> list[str]:
        rows_by_id = _directory_rows(directories)
        if not rows_by_id:
            return []
        settings = await load_settings(main_id)
        subject = await resolve_subject(main_id, user_id)
        scopes = {
            directory_id: directory_scope_ids(directory_id, rows_by_id)
            for directory_id in rows_by_id
        }
        resource_ids: set[str] = set()
        for scope in scopes.values():
            resource_ids.update(scope)
        bindings = await fetch_bindings(main_id, resource_ids)
        visible: list[str] = []
        for directory_id in rows_by_id:
            decision = evaluate_resource(
                subject=subject,
                bindings=bindings,
                settings=settings,
                action="view",
                directory_ids=scopes.get(directory_id, {directory_id}),
            )
            if decision.allowed:
                visible.append(directory_id)
        return visible

    async def require_directory_manage(
        self,
        *,
        main_id: str,
        user_id: str,
        directory_id: str,
    ) -> None:
        settings = await load_settings(main_id)
        subject = await resolve_subject(main_id, user_id)
        directory_map = await fetch_directory_map(main_id, {directory_id})
        scopes = directory_scope_ids(directory_id, directory_map)
        bindings = await fetch_bindings(main_id, scopes)
        decision = evaluate_resource(
            subject=subject,
            bindings=bindings,
            settings=settings,
            action="manage",
            directory_ids=scopes,
        )
        if not decision.allowed:
            raise PermissionError("knowledge_forbidden")

    async def apply_document_query(
        self,
        query: dict[str, Any],
        *,
        main_id: str,
        user_id: str,
        action: str = "view",
    ) -> dict[str, Any]:
        """Push ACL filtering into Mongo so listing/counting stay database-side."""
        settings = await load_settings(main_id)
        subject = await resolve_subject(main_id, user_id)
        if subject.is_superuser:
            return query
        if subject.is_admin and bool(settings.get("admin_full_access", True)):
            return query

        action = normalize_action(action)
        action_rank = PERMISSION_RANK.get(action, 1)
        bindings = await fetch_bindings(main_id)
        if not bindings:
            return query

        allow_docs: set[str] = set()
        deny_docs: set[str] = set()
        allow_dirs: set[str] = set()
        deny_dirs: set[str] = set()
        for binding in bindings:
            if not subject.matches(binding):
                continue
            rank = PERMISSION_RANK.get(str(binding.get("permission") or ""), 0)
            effect = str(binding.get("effect") or EFFECT_ALLOW)
            if effect == EFFECT_DENY and rank > action_rank:
                continue
            if effect == EFFECT_ALLOW and rank < action_rank:
                continue
            resource_id = as_id(binding.get("resource_id"))
            if not resource_id:
                continue
            if str(binding.get("resource_type")) == RESOURCE_DOCUMENT:
                (deny_docs if effect == EFFECT_DENY else allow_docs).add(resource_id)
            elif str(binding.get("resource_type")) == RESOURCE_DIRECTORY:
                (deny_dirs if effect == EFFECT_DENY else allow_dirs).add(resource_id)

        directories = await fetch_all_directories(main_id)

        def expand(directory_ids: set[str]) -> set[str]:
            if not directory_ids:
                return set()
            expanded = set(directory_ids)
            for directory_id, row in directories.items():
                ancestors = {str(item) for item in row.get("path_ids") or []}
                if ancestors & directory_ids:
                    expanded.add(directory_id)
            return expanded

        deny_dir_scope = expand(deny_dirs)
        allow_dir_scope = expand(allow_dirs)

        conditions: list[dict[str, Any]] = [query]
        if deny_docs:
            conditions.append({"_id": {"$nin": sorted(deny_docs)}})
        if deny_dir_scope:
            conditions.append({"knowledge_base_id": {"$nin": sorted(deny_dir_scope)}})

        default_effect = str(settings.get("default_effect") or EFFECT_ALLOW)
        if default_effect == EFFECT_DENY:
            allow_clause: list[dict[str, Any]] = []
            if allow_docs:
                allow_clause.append({"_id": {"$in": sorted(allow_docs)}})
            if allow_dir_scope:
                allow_clause.append({"knowledge_base_id": {"$in": sorted(allow_dir_scope)}})
            conditions.append(
                {"$or": allow_clause} if allow_clause else {"_id": {"$in": []}}
            )

        if len(conditions) == 1:
            return query
        return {"$and": conditions}

    # --- field/chunk masking -------------------------------------------------

    async def _masking_context(
        self,
        *,
        main_id: str,
        user_id: str,
        document_id: str,
    ) -> tuple[bool, list[dict[str, Any]], set[str]]:
        settings = await load_settings(main_id)
        if not bool(settings.get("masking_enabled", True)):
            return False, [], set()
        document = await self._load_document(main_id, document_id) if document_id else None
        if document and is_personal_document(document):
            return False, [], set()
        directory_id = as_id((document or {}).get("knowledge_base_id"))
        directory_map = await fetch_directory_map(main_id, {directory_id} if directory_id else set())
        scopes = directory_scope_ids(directory_id, directory_map)
        policies = await fetch_field_policies(main_id)
        if not policies:
            return False, [], scopes
        subject = await resolve_subject(main_id, user_id)
        applicable = [
            policy for policy in policies
            if policy_applies_to(
                policy,
                document_id=document_id,
                directory_ids=scopes,
            )
        ]
        return True, [
            policy for policy in applicable if not subject_may_see(policy, subject)
        ], scopes

    async def mask_chunk(
        self,
        *,
        main_id: str,
        user_id: str,
        chunk: dict[str, Any],
        document_id: str = "",
    ) -> dict[str, Any]:
        document_id = str(document_id or chunk.get("document_id") or chunk.get("documentId") or "")
        enabled, policies, _ = await self._masking_context(
            main_id=main_id, user_id=user_id, document_id=document_id,
        )
        if not enabled or not policies:
            return chunk
        output = dict(chunk)
        for policy in policies:
            output = redact_candidate(output, policy)
        return output

    async def mask_text(
        self,
        *,
        main_id: str,
        user_id: str,
        text: str,
        document_id: str = "",
    ) -> str:
        enabled, policies, _ = await self._masking_context(
            main_id=main_id, user_id=user_id, document_id=document_id,
        )
        if not enabled or not policies:
            return text
        output = str(text or "")
        for policy in policies:
            output = redact_text(output, policy)
        return output


def decision_trace(decision: Decision) -> dict[str, Any]:
    return decision.to_dict()


def normalize_permission(value: str | None) -> str:
    return normalize_action(value)


def binding_is_deny(binding: dict[str, Any]) -> bool:
    return str(binding.get("effect") or "") == EFFECT_DENY


def resource_kind(value: str) -> str:
    return RESOURCE_DIRECTORY if str(value) == RESOURCE_DIRECTORY else RESOURCE_DOCUMENT
