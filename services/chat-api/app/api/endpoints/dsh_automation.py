"""Administrator control plane for native DSH Workflow and SubAgent features."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from app.api.principal import ApiPrincipal, require_api_principal
from app.dsh_runtime.application import dsh_runtime_application
from app.dsh_runtime.automation.workflow_service import (
    WorkflowConflictError,
    WorkflowNotFoundError,
    WorkflowValidationError,
)
from app.dsh_runtime.errors import DshRuntimeError


router = APIRouter(prefix="/dsh-automation", tags=["dsh-automation"])


class WorkflowDefinitionInput(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    when_to_use: str = Field(default="", alias="whenToUse")
    mode: Literal["visual", "script"] = "visual"
    graph: dict[str, Any] | None = None
    script: str = ""
    graph_stale: bool = Field(default=False, alias="graphStale")


class WorkflowDefinitionUpdate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = None
    when_to_use: str | None = Field(default=None, alias="whenToUse")
    mode: Literal["visual", "script"] | None = None
    graph: dict[str, Any] | None = None
    script: str | None = None
    graph_stale: bool | None = Field(default=None, alias="graphStale")


class StartWorkflowRunRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    conversation_id: str = Field(min_length=1, alias="conversationId")
    definition_id: str | None = Field(default=None, alias="definitionId")
    script: str | None = None
    meta: dict[str, Any] | None = None
    args: Any | None = None


class CancelWorkflowRunRequest(BaseModel):
    reason: str | None = None


class PromptSubAgentRequest(BaseModel):
    text: str = Field(min_length=1)
    delivery: Literal["queue", "steer"] = "queue"


def _result(data: Any) -> dict[str, Any]:
    return {"code": 0, "message": "success", "data": data}


def _require_admin(principal: ApiPrincipal) -> None:
    if principal.kind != "admin_service":
        raise HTTPException(status_code=403, detail="admin_service_required")


async def _execute(awaitable):
    try:
        return await awaitable
    except WorkflowNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except WorkflowConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except WorkflowValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except DshRuntimeError as exc:
        raise HTTPException(status_code=502, detail="dsh_runtime_unavailable") from exc


@router.get("/conversations")
async def list_conversations(
    keyword: str = "",
    limit: int = Query(default=100, ge=1, le=200),
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    service = dsh_runtime_application.require_workflows()
    return _result(await _execute(
        service.list_conversations(principal.main_id, keyword=keyword, limit=limit)
    ))


@router.get("/workflows/definitions")
async def list_definitions(
    keyword: str = "",
    limit: int = Query(default=100, ge=1, le=500),
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    service = dsh_runtime_application.require_workflows()
    return _result(await _execute(
        service.list_definitions(principal.main_id, keyword=keyword, limit=limit)
    ))


@router.post("/workflows/definitions")
async def create_definition(
    payload: WorkflowDefinitionInput,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    service = dsh_runtime_application.require_workflows()
    data = payload.model_dump(by_alias=True)
    return _result(await _execute(
        service.create_definition(
            principal.main_id, created_by="admin", payload=data,
        )
    ))


@router.get("/workflows/definitions/{definition_id}")
async def get_definition(
    definition_id: str,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    service = dsh_runtime_application.require_workflows()
    return _result(await _execute(
        service.get_definition(definition_id, principal.main_id)
    ))


@router.put("/workflows/definitions/{definition_id}")
async def update_definition(
    definition_id: str,
    payload: WorkflowDefinitionUpdate,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    service = dsh_runtime_application.require_workflows()
    data = payload.model_dump(by_alias=True, exclude_unset=True)
    return _result(await _execute(
        service.update_definition(definition_id, principal.main_id, data)
    ))


@router.delete("/workflows/definitions/{definition_id}")
async def delete_definition(
    definition_id: str,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    service = dsh_runtime_application.require_workflows()
    await _execute(service.delete_definition(definition_id, principal.main_id))
    return _result({"deleted": True})


@router.get("/workflows/runs")
async def list_runs(
    conversation_id: str | None = Query(default=None, alias="conversationId"),
    definition_id: str | None = Query(default=None, alias="definitionId"),
    limit: int = Query(default=50, ge=1, le=200),
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    service = dsh_runtime_application.require_workflows()
    return _result(await _execute(
        service.list_runs(
            principal.main_id, conversation_id=conversation_id,
            definition_id=definition_id, limit=limit,
        )
    ))


@router.post("/workflows/runs")
async def start_run(
    payload: StartWorkflowRunRequest,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    service = dsh_runtime_application.require_workflows()
    return _result(await _execute(
        service.start_run(
            principal.main_id,
            conversation_id=payload.conversation_id,
            created_by="admin",
            definition_id=payload.definition_id,
            script=payload.script,
            meta=payload.meta,
            args=payload.args,
        )
    ))


@router.get("/workflows/runs/{run_id}")
async def get_run(
    run_id: str,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    service = dsh_runtime_application.require_workflows()
    return _result(await _execute(
        service.get_run(run_id, principal.main_id)
    ))


@router.post("/workflows/runs/{run_id}/cancel")
async def cancel_run(
    run_id: str,
    payload: CancelWorkflowRunRequest | None = None,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    service = dsh_runtime_application.require_workflows()
    reason = (payload.reason if payload is not None and payload.reason else None) or (
        "cancelled by administrator"
    )
    return _result(await _execute(
        service.cancel_run(run_id, principal.main_id, reason=reason)
    ))


@router.get("/subagents/{conversation_id}")
async def list_subagents(
    conversation_id: str,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    service = dsh_runtime_application.require_subagents()
    return _result(await _execute(
        service.list(conversation_id, principal.main_id)
    ))


@router.post("/subagents/{conversation_id}/{child_id}/messages")
async def prompt_subagent(
    conversation_id: str,
    child_id: str,
    payload: PromptSubAgentRequest,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    service = dsh_runtime_application.require_subagents()
    return _result(await _execute(
        service.prompt(
            conversation_id, child_id, text=payload.text,
            delivery=payload.delivery, main_id=principal.main_id,
        )
    ))


@router.post("/subagents/{conversation_id}/{child_id}/interrupt")
async def interrupt_subagent(
    conversation_id: str,
    child_id: str,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    service = dsh_runtime_application.require_subagents()
    return _result(await _execute(
        service.interrupt(conversation_id, child_id, main_id=principal.main_id)
    ))
