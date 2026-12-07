"""Administrator and internal control plane for DAG workflows."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from app.api.principal import ApiPrincipal, require_api_principal
from app.dsh_runtime.application import dsh_runtime_application

from .executor import DagWorkflowExecutionError
from .service import (
    DagWorkflowConflictError,
    DagWorkflowNotFoundError,
    DagWorkflowValidationError,
)

router = APIRouter(prefix="/dag-workflows", tags=["dag-workflows"])


class DefinitionCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    when_to_use: str = Field(default="", alias="whenToUse")
    graph: dict[str, Any] | None = None
    timeout_ms: int | None = Field(default=None, alias="timeoutMs")


class DefinitionUpdate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = None
    when_to_use: str | None = Field(default=None, alias="whenToUse")
    graph: dict[str, Any] | None = None
    timeout_ms: int | None = Field(default=None, alias="timeoutMs")
    discard_draft: bool = Field(default=False, alias="discardDraft")


class TestRunRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    inputs: dict[str, Any] = Field(default_factory=dict)
    model_instance_id: str = Field(default="", alias="modelInstanceId")


def _require_admin(principal: ApiPrincipal) -> None:
    if principal.kind != "admin_service":
        raise HTTPException(status_code=403, detail="admin_access_required")


async def _execute(awaitable):
    try:
        return await awaitable
    except DagWorkflowNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DagWorkflowValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except DagWorkflowConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except DagWorkflowExecutionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)[:500] or "dag_workflow_failed") from exc


def _service():
    return dsh_runtime_application.require_dag_workflows()


@router.get("/definitions")
async def list_definitions(
    keyword: str = "",
    limit: int = Query(default=100, ge=1, le=500),
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    return await _execute(_service().list_definitions(principal.main_id, keyword=keyword, limit=limit))


@router.post("/definitions")
async def create_definition(
    payload: DefinitionCreate,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    return await _execute(_service().create_definition(
        principal.main_id,
        name=payload.name,
        description=payload.description,
        when_to_use=payload.when_to_use,
        graph=payload.graph,
        timeout_ms=payload.timeout_ms,
        created_by="admin",
    ))


@router.get("/definitions/{definition_id}")
async def get_definition(
    definition_id: str,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    return await _execute(_service().get_definition(definition_id, principal.main_id))


@router.put("/definitions/{definition_id}")
async def update_definition(
    definition_id: str,
    payload: DefinitionUpdate,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    data = payload.model_dump(by_alias=True, exclude_unset=True)
    return await _execute(_service().update_definition(definition_id, principal.main_id, data))


@router.delete("/definitions/{definition_id}")
async def delete_definition(
    definition_id: str,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    await _execute(_service().delete(definition_id, principal.main_id))
    return {"deleted": True}


@router.post("/definitions/{definition_id}/publish")
async def publish_definition(
    definition_id: str,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    return await _execute(_service().publish(definition_id, principal.main_id, published_by="admin"))


@router.post("/definitions/{definition_id}/disable")
async def disable_definition(
    definition_id: str,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    return await _execute(_service().disable(definition_id, principal.main_id))


@router.post("/definitions/{definition_id}/enable")
async def enable_definition(
    definition_id: str,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    return await _execute(_service().enable(definition_id, principal.main_id))


@router.get("/definitions/{definition_id}/versions")
async def list_versions(
    definition_id: str,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    return await _execute(_service().list_versions(definition_id, principal.main_id))


@router.post("/definitions/{definition_id}/test-run")
async def test_run(
    definition_id: str,
    payload: TestRunRequest,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    return await _execute(_service().test_run(
        definition_id,
        principal.main_id,
        inputs=payload.inputs,
        model_instance_id=payload.model_instance_id,
        user_id="admin",
    ))


@router.get("/runs")
async def list_runs(
    definition_id: str | None = Query(default=None, alias="definitionId"),
    limit: int = Query(default=50, ge=1, le=200),
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    return await _execute(_service().list_runs(
        principal.main_id, definition_id=definition_id, limit=limit,
    ))


@router.get("/runs/{run_id}")
async def get_run(
    run_id: str,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    return await _execute(_service().get_run(run_id, principal.main_id))


@router.post("/runs/{run_id}/cancel")
async def cancel_run(
    run_id: str,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    return await _execute(_service().cancel_run(run_id, principal.main_id))
