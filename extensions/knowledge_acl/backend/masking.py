"""Field- and chunk-level redaction for enterprise knowledge content."""

from __future__ import annotations

import re
from typing import Any, Iterable, Mapping

from .subjects import KnowledgeSubject


def policy_applies_to(
    policy: dict[str, Any],
    *,
    document_id: str = "",
    directory_ids: Iterable[str] = (),
) -> bool:
    resource_type = str(policy.get("resource_type") or "all")
    resource_id = str(policy.get("resource_id") or "")
    if resource_type == "all":
        return True
    if resource_type == "document":
        return bool(document_id) and resource_id == document_id
    if resource_type == "directory":
        return resource_id in set(directory_ids)
    return False


def subject_may_see(policy: dict[str, Any], subject: KnowledgeSubject) -> bool:
    visible_to = list(policy.get("visible_to") or [])
    if not visible_to:
        return False
    for item in visible_to:
        if not isinstance(item, dict):
            continue
        if subject.matches_target(
            str(item.get("subject_type") or ""),
            str(item.get("subject_id") or ""),
        ):
            return True
    return False


def _compiled_patterns(policy: Mapping[str, Any]) -> list[re.Pattern[str]]:
    compiled: list[re.Pattern[str]] = []
    for item in policy.get("patterns") or []:
        if isinstance(item, dict):
            expression = str(item.get("regex") or item.get("pattern") or "")
        else:
            expression = str(item or "")
        if not expression:
            continue
        try:
            compiled.append(re.compile(expression))
        except re.error:
            continue
    return compiled


def redact_text(text: str, policy: Mapping[str, Any]) -> str:
    replacement = str(policy.get("replacement") or "[已脱敏]")
    result = str(text or "")
    for pattern in _compiled_patterns(policy):
        result = pattern.sub(replacement, result)
    return result


def _redact_mapping(value: Any, policy: Mapping[str, Any]) -> Any:
    if isinstance(value, str):
        return redact_text(value, policy)
    if isinstance(value, list):
        return [_redact_mapping(item, policy) for item in value]
    if isinstance(value, dict):
        return {key: _redact_mapping(item, policy) for key, item in value.items()}
    return value


def redact_candidate(
    item: dict[str, Any],
    policy: Mapping[str, Any],
    *,
    fields: Iterable[str] = ("text", "contextualText", "titlePath", "metadata"),
) -> dict[str, Any]:
    output = dict(item)
    for field in fields:
        if field in output:
            output[field] = _redact_mapping(output[field], policy)
    return output
