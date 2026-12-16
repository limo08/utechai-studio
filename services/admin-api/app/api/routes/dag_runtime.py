"""Tenant-scoped admin proxy for the isolated DAG workflow control plane."""

from __future__ import annotations

import asyncio
import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.api.deps import get_current_admin_user
from app.core.config import settings

router = APIRouter(prefix="/dag-workflows", tags=["dag-workflows"])


class DefinitionPayload(BaseModel):
    name: str | None = None
    description: str | None = None
    whenToUse: str | None = None
    graph: dict[str, Any] | None = None
    timeoutMs: int | None = None
    discardDraft: bool | None = None


class SharePayload(BaseModel):
    expiresInDays: int | None = 30


class TestRunPayload(BaseModel):
    inputs: dict[str, Any] = {}
    modelInstanceId: str = ""


class OptimizePromptPayload(BaseModel):
    prompt: str = ""
    modelInstanceId: str = ""
    target: str = "system"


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
    url = f"{base}/api/dag-workflows{path}?{urllib.parse.urlencode(params)}"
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
        # A workflow may legitimately run for the 30-minute capability ceiling.
        with urllib.request.urlopen(request, timeout=1900) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        try:
            payload = json.load(exc)
            detail = payload.get("detail") or payload.get("message") or "dag_workflow_request_failed"
        except (ValueError, AttributeError):
            detail = "dag_workflow_request_failed"
        raise HTTPException(status_code=exc.code, detail=detail) from exc
    except urllib.error.URLError as exc:
        raise HTTPException(status_code=502, detail="dag_workflow_service_unavailable") from exc


@router.get("/definitions")
async def list_definitions(
    keyword: str = "",
    limit: int = Query(default=100, ge=1, le=500),
    admin=Depends(get_current_admin_user),
):
    return await asyncio.to_thread(
        _forward, "GET", "/definitions", str(admin["main_id"]),
        None, {"keyword": keyword, "limit": limit},
    )


@router.post("/definitions")
async def create_definition(payload: DefinitionPayload, admin=Depends(get_current_admin_user)):
    return await asyncio.to_thread(
        _forward, "POST", "/definitions", str(admin["main_id"]),
        payload.model_dump(exclude_unset=True),
    )


@router.get("/definitions/{definition_id}")
async def get_definition(definition_id: str, admin=Depends(get_current_admin_user)):
    path = f"/definitions/{urllib.parse.quote(definition_id, safe='')}"
    return await asyncio.to_thread(_forward, "GET", path, str(admin["main_id"]))


@router.put("/definitions/{definition_id}")
async def update_definition(
    definition_id: str, payload: DefinitionPayload, admin=Depends(get_current_admin_user),
):
    path = f"/definitions/{urllib.parse.quote(definition_id, safe='')}"
    return await asyncio.to_thread(
        _forward, "PUT", path, str(admin["main_id"]),
        payload.model_dump(exclude_unset=True),
    )


@router.delete("/definitions/{definition_id}")
async def delete_definition(definition_id: str, admin=Depends(get_current_admin_user)):
    path = f"/definitions/{urllib.parse.quote(definition_id, safe='')}"
    return await asyncio.to_thread(_forward, "DELETE", path, str(admin["main_id"]))


@router.post("/definitions/{definition_id}/publish")
async def publish_definition(definition_id: str, admin=Depends(get_current_admin_user)):
    path = f"/definitions/{urllib.parse.quote(definition_id, safe='')}/publish"
    return await asyncio.to_thread(_forward, "POST", path, str(admin["main_id"]), {})


@router.post("/definitions/{definition_id}/disable")
async def disable_definition(definition_id: str, admin=Depends(get_current_admin_user)):
    path = f"/definitions/{urllib.parse.quote(definition_id, safe='')}/disable"
    return await asyncio.to_thread(_forward, "POST", path, str(admin["main_id"]), {})


@router.post("/definitions/{definition_id}/enable")
async def enable_definition(definition_id: str, admin=Depends(get_current_admin_user)):
    path = f"/definitions/{urllib.parse.quote(definition_id, safe='')}/enable"
    return await asyncio.to_thread(_forward, "POST", path, str(admin["main_id"]), {})


@router.get("/definitions/{definition_id}/versions")
async def list_versions(definition_id: str, admin=Depends(get_current_admin_user)):
    path = f"/definitions/{urllib.parse.quote(definition_id, safe='')}/versions"
    return await asyncio.to_thread(_forward, "GET", path, str(admin["main_id"]))


@router.post("/definitions/{definition_id}/shares")
async def create_share(
    definition_id: str,
    payload: SharePayload | None = None,
    admin=Depends(get_current_admin_user),
):
    path = f"/definitions/{urllib.parse.quote(definition_id, safe='')}/shares"
    body = payload.model_dump(exclude_unset=True) if payload is not None else {}
    return await asyncio.to_thread(
        _forward, "POST", path, str(admin["main_id"]), body,
    )


@router.get("/definitions/{definition_id}/shares")
async def list_shares(definition_id: str, admin=Depends(get_current_admin_user)):
    path = f"/definitions/{urllib.parse.quote(definition_id, safe='')}/shares"
    return await asyncio.to_thread(_forward, "GET", path, str(admin["main_id"]))


@router.delete("/definitions/{definition_id}/shares/{share_id}")
async def revoke_share(
    definition_id: str, share_id: str, admin=Depends(get_current_admin_user),
):
    path = (
        f"/definitions/{urllib.parse.quote(definition_id, safe='')}"
        f"/shares/{urllib.parse.quote(share_id, safe='')}"
    )
    return await asyncio.to_thread(_forward, "DELETE", path, str(admin["main_id"]))


@router.get("/shares/{token}")
async def get_shared_workflow(token: str, admin=Depends(get_current_admin_user)):
    path = f"/shares/{urllib.parse.quote(token, safe='')}"
    return await asyncio.to_thread(_forward, "GET", path, str(admin["main_id"]))


@router.post("/prompt/optimize")
async def optimize_prompt(payload: OptimizePromptPayload, admin=Depends(get_current_admin_user)):
    return await asyncio.to_thread(
        _forward, "POST", "/prompt/optimize", str(admin["main_id"]),
        payload.model_dump(exclude_unset=True),
    )


@router.post("/definitions/{definition_id}/test-run")
async def test_run(
    definition_id: str, payload: TestRunPayload, admin=Depends(get_current_admin_user),
):
    path = f"/definitions/{urllib.parse.quote(definition_id, safe='')}/test-run"
    return await asyncio.to_thread(
        _forward, "POST", path, str(admin["main_id"]),
        payload.model_dump(exclude_unset=True),
    )


@router.get("/runs")
async def list_runs(
    definitionId: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    admin=Depends(get_current_admin_user),
):
    return await asyncio.to_thread(
        _forward, "GET", "/runs", str(admin["main_id"]),
        None, {"definitionId": definitionId, "limit": limit},
    )


@router.get("/runs/{run_id}")
async def get_run(run_id: str, admin=Depends(get_current_admin_user)):
    path = f"/runs/{urllib.parse.quote(run_id, safe='')}"
    return await asyncio.to_thread(_forward, "GET", path, str(admin["main_id"]))


@router.post("/runs/{run_id}/cancel")
async def cancel_run(run_id: str, admin=Depends(get_current_admin_user)):
    path = f"/runs/{urllib.parse.quote(run_id, safe='')}/cancel"
    return await asyncio.to_thread(_forward, "POST", path, str(admin["main_id"]), {})
