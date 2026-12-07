"""Bridge a published DAG workflow into the internal capability registry."""

from __future__ import annotations

from typing import Any

from app.enterprise_capabilities.runtime import CapabilityExecutionContext

from .service import DagWorkflowService


def make_dagflow_handler(service: DagWorkflowService, capability_ref: str):
    async def handler(arguments: dict[str, Any], context: CapabilityExecutionContext) -> dict[str, Any]:
        return await service.execute_published(capability_ref, arguments, context)

    return handler
