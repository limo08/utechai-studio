"""Admin API routes for managing enterprise knowledge ACL rules."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from .. import admin_service as service

router = APIRouter(prefix="/enterprise/knowledge-acl", tags=["enterprise-knowledge-acl"])


def _current_user():
    from app.api.deps import get_current_admin_user

    return get_current_admin_user


def _main_id(current_user: dict) -> str:
    return str(current_user.get("main_id") or "default")


def _actor(current_user: dict) -> str:
    return str(
        current_user.get("username")
        or current_user.get("display_name")
        or current_user.get("_id")
        or "admin"
    )


def _error(exc: Exception) -> HTTPException:
    if isinstance(exc, service.ResourceNotFound):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="acl_resource_not_found")
    if isinstance(exc, service.DuplicateBinding):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail="acl_binding_exists")
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


class BindingPayload(BaseModel):
    resourceType: Literal["directory", "document"]
    resourceId: str = Field(min_length=1)
    subjectType: Literal["everyone", "user", "department", "role", "admin", "admin_role"]
    subjectId: str = ""
    permission: Literal["view", "download", "manage"] = "view"
    effect: Literal["allow", "deny"] = "allow"


class BindingUpdatePayload(BaseModel):
    subjectType: Literal["everyone", "user", "department", "role", "admin", "admin_role"] | None = None
    subjectId: str | None = None
    permission: Literal["view", "download", "manage"] | None = None
    effect: Literal["allow", "deny"] | None = None


class SettingsPayload(BaseModel):
    defaultEffect: Literal["allow", "deny"] | None = None
    adminFullAccess: bool | None = None
    superuserRoleIds: list[str] | None = None
    superuserRoleSystemKeys: list[str] | None = None
    maskingEnabled: bool | None = None


class SubjectRef(BaseModel):
    subjectType: Literal["everyone", "user", "department", "role", "admin", "admin_role"]
    subjectId: str = ""


class PatternPayload(BaseModel):
    name: str = ""
    regex: str = Field(min_length=1)


class FieldPolicyPayload(BaseModel):
    name: str = Field(min_length=1)
    enabled: bool = True
    resourceType: Literal["all", "directory", "document"] = "all"
    resourceId: str = ""
    patterns: list[PatternPayload] = Field(default_factory=list)
    replacement: str = ""
    visibleTo: list[SubjectRef] = Field(default_factory=list)


class FieldPolicyUpdatePayload(BaseModel):
    name: str | None = None
    enabled: bool | None = None
    resourceType: Literal["all", "directory", "document"] | None = None
    resourceId: str | None = None
    patterns: list[PatternPayload] | None = None
    replacement: str | None = None
    visibleTo: list[SubjectRef] | None = None


class EffectivePayload(BaseModel):
    resourceType: Literal["directory", "document"]
    resourceId: str = Field(min_length=1)
    subjectType: Literal["everyone", "user", "department", "role", "admin", "admin_role"]
    subjectId: str = ""
    action: Literal["view", "download", "manage"] = "view"


@router.get("/settings")
async def get_settings(current_user: dict = Depends(_current_user())) -> dict:
    return await service.get_settings(_main_id(current_user))


@router.put("/settings")
async def update_settings(
    payload: SettingsPayload,
    current_user: dict = Depends(_current_user()),
) -> dict:
    try:
        return await service.update_settings(
            _main_id(current_user),
            payload.model_dump(exclude_none=True),
            actor=_actor(current_user),
        )
    except service.InvalidRule as exc:
        raise _error(exc) from exc


@router.get("/subjects")
async def list_subjects(
    keyword: str = Query(default=""),
    limit: int = Query(default=500, ge=1, le=2000),
    current_user: dict = Depends(_current_user()),
) -> dict:
    return await service.list_subjects(_main_id(current_user), keyword=keyword, limit=limit)


@router.get("/bindings")
async def list_bindings(
    resourceType: Literal["directory", "document"] = Query(...),
    resourceId: str = Query(...),
    includeInherited: bool = Query(default=True),
    current_user: dict = Depends(_current_user()),
) -> list[dict]:
    try:
        return await service.list_bindings(
            _main_id(current_user),
            resource_type=resourceType,
            resource_id=resourceId,
            include_inherited=includeInherited,
        )
    except (service.ResourceNotFound, service.InvalidRule) as exc:
        raise _error(exc) from exc


@router.post("/bindings", status_code=status.HTTP_201_CREATED)
async def create_binding(
    payload: BindingPayload,
    current_user: dict = Depends(_current_user()),
) -> dict:
    try:
        return await service.create_binding(
            _main_id(current_user),
            payload.model_dump(),
            actor=_actor(current_user),
        )
    except (service.ResourceNotFound, service.DuplicateBinding, service.InvalidRule) as exc:
        raise _error(exc) from exc


@router.put("/bindings/{binding_id}")
async def update_binding(
    binding_id: str,
    payload: BindingUpdatePayload,
    current_user: dict = Depends(_current_user()),
) -> dict:
    try:
        return await service.update_binding(
            _main_id(current_user),
            binding_id,
            payload.model_dump(exclude_none=True),
            actor=_actor(current_user),
        )
    except (service.ResourceNotFound, service.InvalidRule) as exc:
        raise _error(exc) from exc


@router.delete("/bindings/{binding_id}")
async def delete_binding(
    binding_id: str,
    current_user: dict = Depends(_current_user()),
) -> dict:
    try:
        return await service.delete_binding(
            _main_id(current_user), binding_id, actor=_actor(current_user),
        )
    except service.ResourceNotFound as exc:
        raise _error(exc) from exc


@router.post("/effective-permission")
async def effective_permission(
    payload: EffectivePayload,
    current_user: dict = Depends(_current_user()),
) -> dict:
    try:
        return await service.effective_permission(
            _main_id(current_user), payload.model_dump(),
        )
    except (service.ResourceNotFound, service.InvalidRule) as exc:
        raise _error(exc) from exc


@router.get("/field-policies")
async def list_field_policies(current_user: dict = Depends(_current_user())) -> list[dict]:
    return await service.list_field_policies(_main_id(current_user))


@router.post("/field-policies", status_code=status.HTTP_201_CREATED)
async def create_field_policy(
    payload: FieldPolicyPayload,
    current_user: dict = Depends(_current_user()),
) -> dict:
    try:
        return await service.create_field_policy(
            _main_id(current_user),
            payload.model_dump(),
            actor=_actor(current_user),
        )
    except service.InvalidRule as exc:
        raise _error(exc) from exc


@router.put("/field-policies/{policy_id}")
async def update_field_policy(
    policy_id: str,
    payload: FieldPolicyUpdatePayload,
    current_user: dict = Depends(_current_user()),
) -> dict:
    try:
        return await service.update_field_policy(
            _main_id(current_user),
            policy_id,
            payload.model_dump(exclude_none=True),
            actor=_actor(current_user),
        )
    except (service.ResourceNotFound, service.InvalidRule) as exc:
        raise _error(exc) from exc


@router.delete("/field-policies/{policy_id}")
async def delete_field_policy(
    policy_id: str,
    current_user: dict = Depends(_current_user()),
) -> dict:
    try:
        return await service.delete_field_policy(
            _main_id(current_user), policy_id, actor=_actor(current_user),
        )
    except service.ResourceNotFound as exc:
        raise _error(exc) from exc
