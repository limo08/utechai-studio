"""Administrator and internal control plane for DAG workflows."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from app.api.principal import ApiPrincipal, require_api_principal
from app.dsh_runtime.application import dsh_runtime_application
from app.infrastructure.request_context import reset_request_context, set_request_context
from app.llm.configured_models import (
    build_llm_client_from_config,
    get_default_model_config,
    get_model_config,
)
from app.llm.types import Message, Role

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


class ShareCreateRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    expires_in_days: int | None = Field(default=30, ge=1, le=365, alias="expiresInDays")


class OptimizePromptRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    prompt: str = Field(default="", max_length=20000)
    model_instance_id: str = Field(default="", alias="modelInstanceId")
    target: str = Field(default="system")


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


@router.post("/prompt/optimize")
async def optimize_prompt(
    payload: OptimizePromptRequest,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    text = payload.prompt.strip()
    if not text:
        raise HTTPException(status_code=400, detail="prompt_required")
    try:
        if payload.model_instance_id:
            model_config = await get_model_config(payload.model_instance_id, principal.main_id)
        else:
            model_config = await get_default_model_config(principal.main_id)
        if not model_config:
            raise HTTPException(status_code=400, detail="no_chat_model_configured")
        system_instruction = (
            "你是一名专业的提示词工程师。请在不改变用户原始意图的前提下，优化并补全下面的工作流节点提示词，"
            "使其结构清晰、指令明确、可执行性更强。\n"
            "要求：\n"
            "1. 保留所有 {{变量}} 引用，不得删除或改动变量名。\n"
            "2. 保留原文中的角色设定、任务目标、约束条件和输出格式要求；缺失时可以适当补充。\n"
            "3. 直接输出优化后的提示词正文，不要输出解释、思考过程、Markdown 代码围栏或多余前后缀。"
        )
        previous = set_request_context({
            "main_id": principal.main_id,
            "user_id": "admin",
            "configured_model": model_config,
        })
        try:
            client = build_llm_client_from_config(
                model_config,
                streaming=False,
                intent="chat",
                stage="dagflow:prompt_optimize",
                output_spec={
                    "main_id": principal.main_id,
                    "user_id": "admin",
                },
            )
            response = await client.ainvoke(
                [
                    Message(role=Role.SYSTEM, content=system_instruction),
                    Message(role=Role.USER, content=f"原提示词如下：\n{text}"),
                ],
                temperature=0.3,
                max_tokens=4000,
            )
        finally:
            reset_request_context(previous)
        content = response.content
        if not isinstance(content, str):
            content = str(content or "")
        result = content.strip()
        if result.startswith("```") and result.endswith("```"):
            lines = result.splitlines()
            if len(lines) >= 3:
                result = "\n".join(lines[1:-1]).strip()
        return {"prompt": result or text}
    except HTTPException:
        raise
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)[:300] or "prompt_optimize_failed") from exc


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


@router.post("/definitions/{definition_id}/shares")
async def create_share(
    definition_id: str,
    payload: ShareCreateRequest,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    return await _execute(_service().create_share(
        definition_id,
        principal.main_id,
        created_by="admin",
        expires_in_days=payload.expires_in_days,
    ))


@router.get("/definitions/{definition_id}/shares")
async def list_shares(
    definition_id: str,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    return await _execute(_service().list_shares(definition_id, principal.main_id))


@router.delete("/definitions/{definition_id}/shares/{share_id}")
async def revoke_share(
    definition_id: str,
    share_id: str,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    _require_admin(principal)
    return await _execute(_service().revoke_share(definition_id, share_id, principal.main_id))


@router.get("/shares/{token}")
async def get_shared_workflow(
    token: str,
    principal: ApiPrincipal = Depends(require_api_principal),
):
    return await _execute(_service().get_shared_workflow(token, principal.main_id))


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
