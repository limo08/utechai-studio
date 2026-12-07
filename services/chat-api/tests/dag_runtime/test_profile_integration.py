from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from app.dag_runtime.catalog import DagWorkflowCatalog
from app.dsh_runtime.profile.tools import ToolProfileCompiler
from test_service_lifecycle import FakeDb, _service


class EmptyExternalTools:
    async def list_enabled(self, tenant_id: str, user_id: str):
        return []


class EmptyWorkflowCatalog:
    async def list_enabled(self, tenant_id: str, user_id: str):
        return []


def _compile(compiler: ToolProfileCompiler):
    return asyncio.run(compiler.compile(tenant_id="tenant", user_id="user"))


def test_empty_workflow_catalog_keeps_profile_identical():
    without = _compile(ToolProfileCompiler(EmptyExternalTools()))
    with_empty = _compile(ToolProfileCompiler(
        EmptyExternalTools(), workflow_catalog=EmptyWorkflowCatalog(),
    ))
    assert without == with_empty == ()


def test_published_workflow_becomes_a_model_tool_and_disable_removes_it():
    db = FakeDb()
    service = _service(db)
    created = asyncio.run(service.create_definition(
        "tenant",
        name="Refund Flow",
        description="Look up the refund policy.",
        when_to_use="用户咨询退款政策时",
    ))
    asyncio.run(service.publish(created["id"], "tenant"))

    compiler = ToolProfileCompiler(
        EmptyExternalTools(), workflow_catalog=DagWorkflowCatalog(db),
    )
    tools = _compile(compiler)
    assert len(tools) == 1
    assert tools[0].name == created["toolName"]
    assert tools[0].source_type == "internal"
    assert tools[0].capability_ref == f"dagflow.{created['id']}@v1"
    assert tools[0].risk_level == "write"
    assert tools[0].required_scopes == ("capabilities:write",)
    assert tools[0].output_validation == "none"
    assert "何时使用" in tools[0].description
    assert tools[0].input_schema["properties"]["input"]["type"] == "string"

    asyncio.run(service.disable(created["id"], "tenant"))
    assert _compile(compiler) == ()
