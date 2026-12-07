from __future__ import annotations

import asyncio

import pytest

from app.dag_runtime.catalog import DagWorkflowCatalog
from app.enterprise_capabilities.runtime import CapabilityHandlerRegistry


def test_prefix_factory_resolves_dynamic_reference():
    registry = CapabilityHandlerRegistry()
    seen = []

    def factory(ref):
        seen.append(ref)

        async def handler(arguments, context):
            return {"ref": ref}

        return handler

    registry.register_prefix("dagflow.", factory)
    handler = registry.require("dagflow." + "a" * 32 + "@v1")
    assert seen == ["dagflow." + "a" * 32 + "@v1"]
    assert callable(handler)
    assert registry.refs() == ()


def test_exact_handler_wins_over_prefix():
    registry = CapabilityHandlerRegistry()
    exact = object()
    registry.register("dagflow.exact@v1", exact)
    registry.register_prefix("dagflow.", lambda ref: None)
    assert registry.require("dagflow.exact@v1") is exact


class _Repo:
    def __init__(self, rows):
        self.rows = rows

    async def list_published(self, tenant_id):
        return self.rows


def test_catalog_compiles_only_published_rows():
    catalog = DagWorkflowCatalog.__new__(DagWorkflowCatalog)
    catalog._repository = _Repo([
        {
            "definition_id": "b" * 32,
            "slug": "invoice_check",
            "name": "Invoice check",
            "description": "Validates invoices",
            "when_to_use": "When the user uploads an invoice",
            "graph": {"version": 1, "nodes": [], "edges": []},
            "input_schema": {"type": "object", "properties": {}},
            "output_schema": {"type": "object", "properties": {}},
            "timeout_ms": 120000,
        },
        {"definition_id": "", "slug": "", "graph": {}},
    ])
    rows = asyncio.run(catalog.list_enabled("tenant", "user"))
    assert len(rows) == 1
    row = rows[0]
    assert row.tool_name == "dagflow_invoice_check"
    assert row.capability_ref == "dagflow." + "b" * 32 + "@v1"
    assert row.risk_level == "write"
    assert row.timeout_ms == 120000
