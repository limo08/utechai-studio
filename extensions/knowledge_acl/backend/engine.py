"""Pure allow/deny decision engine for enterprise knowledge ACL."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

from .constants import (
    DEFAULT_SETTINGS,
    EFFECT_ALLOW,
    EFFECT_DENY,
    PERMISSION_RANK,
    RESOURCE_DIRECTORY,
    RESOURCE_DOCUMENT,
    normalize_action,
)
from .subjects import KnowledgeSubject


@dataclass(frozen=True)
class Decision:
    allowed: bool
    protected: bool
    reason: str
    matched_bindings: tuple[dict[str, Any], ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "protected": self.protected,
            "reason": self.reason,
            "matchedBindings": [dict(item) for item in self.matched_bindings],
        }


def merge_settings(values: Mapping[str, Any] | None) -> dict[str, Any]:
    return {**DEFAULT_SETTINGS, **dict(values or {})}


def binding_applies_to(
    binding: dict[str, Any],
    *,
    document_id: str = "",
    directory_ids: Iterable[str] = (),
) -> bool:
    resource_type = str(binding.get("resource_type") or "")
    resource_id = str(binding.get("resource_id") or "")
    if resource_type == RESOURCE_DOCUMENT:
        return bool(document_id) and resource_id == document_id
    if resource_type == RESOURCE_DIRECTORY:
        return resource_id in set(directory_ids)
    return False


def _permission_allows(binding: dict[str, Any], action: str) -> bool:
    rank = PERMISSION_RANK.get(str(binding.get("permission") or ""), 0)
    return rank >= PERMISSION_RANK.get(action, 1)


def _permission_denies(binding: dict[str, Any], action: str) -> bool:
    rank = PERMISSION_RANK.get(str(binding.get("permission") or ""), 99)
    return rank <= PERMISSION_RANK.get(action, 1)


def evaluate_resource(
    *,
    subject: KnowledgeSubject,
    bindings: Iterable[dict[str, Any]],
    settings: Mapping[str, Any] | None = None,
    action: str = "view",
    document_id: str = "",
    directory_ids: Iterable[str] = (),
) -> Decision:
    """Evaluate one document/directory against direct and inherited bindings.

    Rules:
    - Superusers and (when enabled) admin accounts bypass visibility rules.
    - A resource becomes *protected* as soon as any rule targets it or an
      ancestor directory.
    - Deny always overrides allow.
    - Unprotected resources fall back to the tenant ``default_effect``.
    """

    action = normalize_action(action)
    effective_settings = merge_settings(settings)
    directory_id_set = {str(item) for item in directory_ids if str(item or "")}

    if subject.is_superuser:
        return Decision(True, False, "superuser")
    if subject.is_admin and bool(effective_settings.get("admin_full_access", True)):
        return Decision(True, False, "admin_full_access")

    relevant = [
        binding
        for binding in bindings
        if binding_applies_to(
            binding,
            document_id=document_id,
            directory_ids=directory_id_set,
        )
    ]
    if not relevant:
        allowed = str(effective_settings.get("default_effect") or EFFECT_ALLOW) == EFFECT_ALLOW
        return Decision(allowed, False, "tenant_default")

    matched: list[dict[str, Any]] = []
    denied = False
    allowed = False
    for binding in relevant:
        if not subject.matches(binding):
            continue
        matched.append(binding)
        effect = str(binding.get("effect") or EFFECT_ALLOW)
        if effect == EFFECT_DENY and _permission_denies(binding, action):
            denied = True
        elif effect == EFFECT_ALLOW and _permission_allows(binding, action):
            allowed = True

    if denied:
        return Decision(False, True, "explicit_deny", tuple(matched))
    if allowed:
        return Decision(True, True, "explicit_allow", tuple(matched))
    return Decision(False, True, "no_matching_allow", tuple(matched))


def directory_scope_ids(
    directory_id: str,
    rows_by_id: Mapping[str, Mapping[str, Any]],
) -> set[str]:
    """Return the directory itself plus every ancestor id from ``path_ids``."""
    directory_id = str(directory_id or "")
    if not directory_id:
        return set()
    ids = {directory_id}
    row = rows_by_id.get(directory_id) or {}
    for item in row.get("path_ids") or []:
        text = str(item or "")
        if text:
            ids.add(text)
    # Fall back to parent_id when a legacy row does not carry path_ids.
    parent_id = str(row.get("parent_id") or "")
    while parent_id and parent_id not in ids:
        ids.add(parent_id)
        parent = rows_by_id.get(parent_id) or {}
        parent_id = str(parent.get("parent_id") or "")
    return ids
