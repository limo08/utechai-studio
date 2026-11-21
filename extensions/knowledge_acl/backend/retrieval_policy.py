"""Synchronous enterprise retrieval policy for document-parser."""

from __future__ import annotations

from typing import Any, Sequence

from .engine import directory_scope_ids, evaluate_resource
from .masking import policy_applies_to, redact_candidate, subject_may_see
from .store_common import as_id, is_personal_document
from .store_sync import (
    fetch_bindings,
    fetch_directory_map,
    fetch_documents,
    fetch_field_policies,
    load_settings,
    resolve_subject,
)


class EnterpriseRetrievalAccessPolicy:
    """Authorize retrieval candidates and mask protected fields.

    Personal knowledge keeps the community owner/share rules by delegating to
    ``OpenSourceKnowledgeRetrievalAccessPolicy`` first. Organization knowledge
    is then evaluated against the enterprise directory/document ACL and the
    matching field-redaction policies.
    """

    def filter_candidates(
        self,
        items: list[dict[str, Any]],
        *,
        main_id: str,
        user_id: str,
    ) -> list[dict[str, Any]]:
        rows = list(items or [])
        if not rows:
            return []

        from app.services.retrieval_access_policy import (
            OpenSourceKnowledgeRetrievalAccessPolicy,
        )

        base = OpenSourceKnowledgeRetrievalAccessPolicy().filter_candidates(
            rows,
            main_id=main_id,
            user_id=user_id,
        )
        if not base:
            return []

        settings = load_settings(main_id)
        subject = resolve_subject(main_id, user_id)
        document_ids = {
            as_id(item.get("documentId"))
            for item in base
            if as_id(item.get("documentId"))
        }
        documents = fetch_documents(main_id, document_ids)
        directory_ids = {
            as_id(document.get("knowledge_base_id"))
            for document in documents.values()
            if as_id(document.get("knowledge_base_id"))
        }
        directory_map = fetch_directory_map(main_id, directory_ids)

        scopes_by_document: dict[str, set[str]] = {}
        resource_ids: set[str] = set(document_ids)
        for document_id, document in documents.items():
            scope = directory_scope_ids(
                as_id(document.get("knowledge_base_id")),
                directory_map,
            )
            scopes_by_document[document_id] = scope
            resource_ids.update(scope)
        bindings = fetch_bindings(main_id, resource_ids)

        visible: list[dict[str, Any]] = []
        for item in base:
            document_id = as_id(item.get("documentId"))
            document = documents.get(document_id) or {}
            if is_personal_document(document):
                visible.append(item)
                continue
            decision = evaluate_resource(
                subject=subject,
                bindings=bindings,
                settings=settings,
                action="view",
                document_id=document_id,
                directory_ids=scopes_by_document.get(document_id, set()),
            )
            if decision.allowed:
                visible.append(item)

        return self._apply_masking(
            visible,
            main_id=main_id,
            subject=subject,
            settings=settings,
            documents=documents,
            scopes_by_document=scopes_by_document,
        )

    def _apply_masking(
        self,
        items: Sequence[dict[str, Any]],
        *,
        main_id: str,
        subject: Any,
        settings: dict[str, Any],
        documents: dict[str, dict[str, Any]],
        scopes_by_document: dict[str, set[str]],
    ) -> list[dict[str, Any]]:
        if not items or not bool(settings.get("masking_enabled", True)):
            return list(items)
        policies = fetch_field_policies(main_id)
        if not policies:
            return list(items)

        output: list[dict[str, Any]] = []
        for item in items:
            document_id = as_id(item.get("documentId"))
            document = documents.get(document_id) or {}
            if is_personal_document(document):
                output.append(item)
                continue
            scopes = scopes_by_document.get(document_id, set())
            applicable = [
                policy for policy in policies
                if policy_applies_to(
                    policy,
                    document_id=document_id,
                    directory_ids=scopes,
                )
                and not subject_may_see(policy, subject)
            ]
            masked = item
            for policy in applicable:
                masked = redact_candidate(masked, policy)
            output.append(masked)
        return output


def create_retrieval_access_policy() -> EnterpriseRetrievalAccessPolicy:
    return EnterpriseRetrievalAccessPolicy()
