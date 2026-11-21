"""Small helpers shared by the sync and async ACL data adapters."""

from __future__ import annotations

from typing import Any, Iterable

from bson import ObjectId


def id_variants(value: Any) -> list[Any]:
    text = str(value or "").strip()
    if not text:
        return []
    if ObjectId.is_valid(text):
        return [ObjectId(text), text]
    return [text]


def id_variants_for(values: Iterable[Any]) -> list[Any]:
    output: list[Any] = []
    seen: set[str] = set()
    for value in values:
        for variant in id_variants(value):
            marker = f"{type(variant).__name__}:{variant}"
            if marker in seen:
                continue
            seen.add(marker)
            output.append(variant)
    return output


def as_id(value: Any) -> str:
    return str(value or "")


def direct_binding_key(binding: dict[str, Any]) -> tuple[str, str, str, str, str]:
    return (
        str(binding.get("resource_type") or ""),
        str(binding.get("resource_id") or ""),
        str(binding.get("subject_type") or ""),
        str(binding.get("subject_id") or ""),
        str(binding.get("permission") or ""),
    )


def is_personal_document(document: dict[str, Any]) -> bool:
    return str(document.get("scope") or "organization") == "personal"
