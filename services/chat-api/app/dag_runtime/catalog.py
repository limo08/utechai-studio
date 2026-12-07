"""Dynamic catalog that exposes published DAG workflows as model tools."""

from __future__ import annotations

from typing import Any

from app.enterprise_capabilities.runtime import CapabilityDefinition

from .graph import graph_version
from .repository import DagWorkflowRepository


def _description(row: dict[str, Any]) -> str:
    name = str(row.get("name") or "Workflow")
    description = str(row.get("description") or "").strip()
    when_to_use = str(row.get("when_to_use") or "").strip()
    parts = [description or name]
    if when_to_use:
        parts.append(f"何时使用：{when_to_use}")
    return "\n".join(parts)[:4000]


class DagWorkflowCatalog:
    """Compile every published workflow of a tenant into a capability contract.

    Model-facing tools are derived at profile-compile time, so publishing or
    disabling a workflow takes effect at the next conversation turn boundary.
    """

    def __init__(self, db: Any) -> None:
        self._repository = DagWorkflowRepository(db)

    async def list_enabled(self, tenant_id: str, user_id: str) -> list[CapabilityDefinition]:
        rows = await self._repository.list_published(tenant_id)
        definitions: list[CapabilityDefinition] = []
        for row in rows:
            slug = str(row.get("slug") or "").strip()
            definition_id = str(row.get("definition_id") or "").strip()
            if not slug or not definition_id:
                continue
            graph = row.get("graph")
            if not isinstance(graph, dict):
                continue
            name = str(row.get("name") or "Workflow")
            definitions.append(CapabilityDefinition(
                capability_ref=f"dagflow.{definition_id}@v1",
                tool_name=f"dagflow_{slug}",
                version=graph_version(graph, name=name, description=str(row.get("description") or "")),
                domain="dagflow",
                display_name=name[:256],
                description=_description(row),
                input_schema=dict(row.get("input_schema") or {"type": "object", "properties": {}}),
                output_schema=dict(row.get("output_schema") or {}),
                output_validation="none",
                risk_level="write",
                approval_required=False,
                required_scopes=("capabilities:write",),
                timeout_ms=int(row.get("timeout_ms") or 300_000),
                cancellable=True,
                idempotent=False,
                delivery_mode="model_synthesized",
                consumes_execution_evidence=False,
            ))
        return definitions
