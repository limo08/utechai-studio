"""Subject identity helpers shared by the async and sync ACL adapters."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

from .constants import (
    DEFAULT_SUPERUSER_SYSTEM_KEYS,
    SUBJECT_ADMIN,
    SUBJECT_ADMIN_ROLE,
    SUBJECT_DEPARTMENT,
    SUBJECT_EVERYONE,
    SUBJECT_ROLE,
    SUBJECT_USER,
)


@dataclass(frozen=True)
class KnowledgeSubject:
    main_id: str
    user_id: str = ""
    is_admin: bool = False
    is_superuser: bool = False
    user_ids: frozenset[str] = field(default_factory=frozenset)
    admin_ids: frozenset[str] = field(default_factory=frozenset)
    admin_roles: frozenset[str] = field(default_factory=frozenset)
    department_ids: frozenset[str] = field(default_factory=frozenset)
    role_ids: frozenset[str] = field(default_factory=frozenset)

    @property
    def identifiers(self) -> set[tuple[str, str]]:
        values: set[tuple[str, str]] = {(SUBJECT_EVERYONE, "")}
        values.update((SUBJECT_USER, item) for item in self.user_ids if item)
        values.update((SUBJECT_ADMIN, item) for item in self.admin_ids if item)
        values.update((SUBJECT_ADMIN_ROLE, item) for item in self.admin_roles if item)
        values.update((SUBJECT_DEPARTMENT, item) for item in self.department_ids if item)
        values.update((SUBJECT_ROLE, item) for item in self.role_ids if item)
        return values

    def matches(self, binding: dict[str, Any]) -> bool:
        subject_type = str(binding.get("subject_type") or "")
        if subject_type == SUBJECT_EVERYONE:
            return True
        return (subject_type, str(binding.get("subject_id") or "")) in self.identifiers

    def matches_target(self, subject_type: str, subject_id: str) -> bool:
        if subject_type == SUBJECT_EVERYONE:
            return True
        return (subject_type, str(subject_id or "")) in self.identifiers

    def with_target(self, subject_type: str, subject_id: str) -> "KnowledgeSubject":
        """Return a subject that matches exactly one configured target (preview)."""
        subject_id = str(subject_id or "")
        return KnowledgeSubject(
            main_id=self.main_id,
            user_id=self.user_id,
            is_admin=self.is_admin,
            is_superuser=self.is_superuser,
            user_ids=self.user_ids | ({subject_id} if subject_type == SUBJECT_USER else set()),
            admin_ids=self.admin_ids | ({subject_id} if subject_type == SUBJECT_ADMIN else set()),
            admin_roles=self.admin_roles | ({subject_id} if subject_type == SUBJECT_ADMIN_ROLE else set()),
            department_ids=self.department_ids | ({subject_id} if subject_type == SUBJECT_DEPARTMENT else set()),
            role_ids=self.role_ids | ({subject_id} if subject_type == SUBJECT_ROLE else set()),
        )


def build_subject(
    *,
    main_id: str,
    user_id: str,
    user_ids: Iterable[str] = (),
    admin_ids: Iterable[str] = (),
    admin_roles: Iterable[str] = (),
    department_ids: Iterable[str] = (),
    role_ids: Iterable[str] = (),
    role_system_keys: Iterable[str] = (),
    is_admin: bool = False,
    settings: dict[str, Any] | None = None,
) -> KnowledgeSubject:
    settings = settings or {}
    superuser_ids = {str(item) for item in settings.get("superuser_role_ids") or []}
    superuser_keys = {
        str(item)
        for item in settings.get("superuser_role_system_keys")
        or DEFAULT_SUPERUSER_SYSTEM_KEYS
    }
    normalized_roles = {str(item) for item in role_ids if str(item or "")}
    is_superuser = bool(normalized_roles & superuser_ids) or any(
        str(key or "") in superuser_keys for key in role_system_keys
    )
    return KnowledgeSubject(
        main_id=str(main_id or "default"),
        user_id=str(user_id or ""),
        is_admin=bool(is_admin),
        is_superuser=is_superuser,
        user_ids=frozenset(str(item) for item in user_ids if str(item or "")),
        admin_ids=frozenset(str(item) for item in admin_ids if str(item or "")),
        admin_roles=frozenset(str(item) for item in admin_roles if str(item or "")),
        department_ids=frozenset(str(item) for item in department_ids if str(item or "")),
        role_ids=frozenset(normalized_roles),
    )
