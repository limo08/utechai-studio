"""Admin-only proxy for DSH Workflow Studio and SubAgent Console."""

from __future__ import annotations

import asyncio
import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.api.operations_access import get_system_operator
from app.core.config import settings

router = APIRouter()


class DefinitionPayload(BaseModel):
    name: str | None = None
    description: str | None = None
    whenToUse: str | None = None
    mode: str | None = None
    graph: dict[str, Any] | None = None
    script: str | None = None
    graphStale: bool | None = None


class StartRunPayload(BaseModel):
    conversationId: str
    definitionId: str | None = None
    script: str | None = None
    meta: dict[str, Any] | None = None
    args: Any | None = None


class CancelRunPayload(BaseModel):
    reason: str | None = None


class PromptSubAgentPayload(BaseModel):
    text: str
    delivery: str = "queue"


def _forward(
    method: str,
    path: str,
    main_id: str,
    body: dict[str, Any] | None = None,
    query: dict[str, Any] | None = None,
) -> Any:
    params = {key: value for key, value in (query or {}).items() if value is not None and value != ""}
    params["mainId"] = main_id
    base = str(settings.backend_base_url).rstrip("/")
    url = f"{base}/api/dsh-automation{path}?{urllib.parse.urlencode(params)}"
    headers = {
        "Accept": "application/json",
        "X-UTECH-Service-Token": settings.backend_service_token,
    }
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        try:
            payload = json.load(exc)
            detail = payload.get("detail") or payload.get("message") or "dsh_automation_request_failed"
        except (ValueError, AttributeError):
            detail = "dsh_automation_request_failed"
        raise HTTPException(status_code=exc.code, detail=detail) from exc
    except urllib.error.URLError as exc:
        raise HTTPException(status_code=502, detail="dsh_automation_service_unavailable") from exc


@router.get("/conversations")
async def list_conversations(
    keyword: str = "",
    limit: int = Query(default=100, ge=1, le=200),
    admin=Depends(get_system_operator),
):
    return await asyncio.to_thread(
        _forward, "GET", "/conversations", str(admin["main_id"]),
        None, {"keyword": keyword, "limit": limit},
    )


@router.get("/workflows/definitions")
async def list_definitions(
    keyword: str = "",
    limit: int = Query(default=100, ge=1, le=500),
    admin=Depends(get_system_operator),
):
    return await asyncio.to_thread(
        _forward, "GET", "/workflows/definitions", str(admin["main_id"]),
        None, {"keyword": keyword, "limit": limit},
    )


@router.post("/workflows/definitions")
async def create_definition(payload: DefinitionPayload, admin=Depends(get_system_operator)):
    return await asyncio.to_thread(
        _forward, "POST", "/workflows/definitions", str(admin["main_id"]),
        payload.model_dump(exclude_unset=True),
    )


@router.get("/workflows/definitions/{definition_id}")
async def get_definition(definition_id: str, admin=Depends(get_system_operator)):
    path = f"/workflows/definitions/{urllib.parse.quote(definition_id, safe='')}"
    return await asyncio.to_thread(
        _forward, "GET", path, str(admin["main_id"]),
    )


@router.put("/workflows/definitions/{definition_id}")
async def update_definition(
    definition_id: str, payload: DefinitionPayload, admin=Depends(get_system_operator),
):
    path = f"/workflows/definitions/{urllib.parse.quote(definition_id, safe='')}"
    return await asyncio.to_thread(
        _forward, "PUT", path, str(admin["main_id"]), payload.model_dump(exclude_unset=True),
    )


@router.delete("/workflows/definitions/{definition_id}")
async def delete_definition(definition_id: str, admin=Depends(get_system_operator)):
    path = f"/workflows/definitions/{urllib.parse.quote(definition_id, safe='')}"
    return await asyncio.to_thread(
        _forward, "DELETE", path, str(admin["main_id"]),
    )


@router.get("/workflows/runs")
async def list_runs(
    conversationId: str | None = None,
    definitionId: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    admin=Depends(get_system_operator),
):
    return await asyncio.to_thread(
        _forward, "GET", "/workflows/runs", str(admin["main_id"]), None,
        {"conversationId": conversationId, "definitionId": definitionId, "limit": limit},
    )


@router.post("/workflows/runs")
async def start_run(payload: StartRunPayload, admin=Depends(get_system_operator)):
    return await asyncio.to_thread(
        _forward, "POST", "/workflows/runs", str(admin["main_id"]),
        payload.model_dump(exclude_unset=True),
    )


@router.get("/workflows/runs/{run_id}")
async def get_run(run_id: str, admin=Depends(get_system_operator)):
    path = f"/workflows/runs/{urllib.parse.quote(run_id, safe='')}"
    return await asyncio.to_thread(
        _forward, "GET", path, str(admin["main_id"]),
    )


@router.post("/workflows/runs/{run_id}/cancel")
async def cancel_run(
    run_id: str, payload: CancelRunPayload | None = None, admin=Depends(get_system_operator),
):
    path = f"/workflows/runs/{urllib.parse.quote(run_id, safe='')}/cancel"
    body = payload.model_dump(exclude_unset=True) if payload is not None else {}
    return await asyncio.to_thread(
        _forward, "POST", path, str(admin["main_id"]), body,
    )


@router.get("/subagents/{conversation_id}")
async def list_subagents(conversation_id: str, admin=Depends(get_system_operator)):
    path = f"/subagents/{urllib.parse.quote(conversation_id, safe='')}"
    return await asyncio.to_thread(
        _forward, "GET", path, str(admin["main_id"]),
    )


@router.post("/subagents/{conversation_id}/{child_id}/messages")
async def prompt_subagent(
    conversation_id: str, child_id: str,
    payload: PromptSubAgentPayload, admin=Depends(get_system_operator),
):
    path = (
        f"/subagents/{urllib.parse.quote(conversation_id, safe='')}/"
        f"{urllib.parse.quote(child_id, safe='')}/messages"
    )
    return await asyncio.to_thread(
        _forward, "POST", path, str(admin["main_id"]), payload.model_dump(),
    )


@router.post("/subagents/{conversation_id}/{child_id}/interrupt")
async def interrupt_subagent(
    conversation_id: str, child_id: str, admin=Depends(get_system_operator),
):
    path = (
        f"/subagents/{urllib.parse.quote(conversation_id, safe='')}/"
        f"{urllib.parse.quote(child_id, safe='')}/interrupt"
    )
    return await asyncio.to_thread(
        _forward, "POST", path, str(admin["main_id"]), {},
    )
