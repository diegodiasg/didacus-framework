"""Tenant user management endpoints (scaffold)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from wa_runtime.repos import tenant_users as tenant_user_repo
from wa_runtime.services import audit

from apps.api.settings import ApiSettings

from .deps import enforce_role, get_db, get_request_meta, require_actor_id, verify_api_key

router = APIRouter(prefix="/v1/tenant-users", tags=["tenant-users"])
settings = ApiSettings()

ADMIN_ROLES = ("admin",)


class TenantUserCreateRequest(BaseModel):
    tenant_id: str
    email: str
    role: str = Field(default="viewer")
    status: str = Field(default="active")


class TenantUserUpdateRequest(BaseModel):
    email: str | None = None
    role: str | None = None
    status: str | None = None


@router.get("")
async def list_tenant_users(
    tenant_id: str = Query(...),
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
) -> list[dict[str, Any]]:
    verify_api_key(tenant_id, api_key, session)
    enforce_role(session, tenant_id, actor_id, ("viewer", "operator", "admin"))
    users = tenant_user_repo.list_users(session, tenant_id)
    return [
        {
            "id": str(user.id),
            "email": user.email,
            "status": user.status,
            "role": user.role,
        }
        for user in users
    ]


@router.post("")
async def create_tenant_user(
    body: TenantUserCreateRequest,
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
    request_meta=Depends(get_request_meta),
) -> dict[str, Any]:
    verify_api_key(body.tenant_id, api_key, session)
    enforce_role(session, body.tenant_id, actor_id, ADMIN_ROLES)
    user = tenant_user_repo.create_user(
        session,
        tenant_id=body.tenant_id,
        email=body.email,
        role=body.role,
        status=body.status,
    )
    audit.record_audit(
        session=session,
        tenant_id=body.tenant_id,
        actor_type="api",
        actor_id=actor_id,
        action="tenant_user.create",
        resource_type="tenant_user",
        resource_id=str(user.id),
        metadata={
            "email_hash": audit.fingerprint(user.email, salt=body.tenant_id),
            "role": user.role,
            "status": user.status,
        },
        ip_address=request_meta.ip_address,
        user_agent=request_meta.user_agent,
        payload_hash=audit.hash_payload(body.model_dump()),
        correlation_id=request_meta.correlation_id,
    )
    return {
        "id": str(user.id),
        "email": user.email,
        "status": user.status,
        "role": user.role,
    }


@router.get("/{user_id}")
async def get_tenant_user(
    user_id: str,
    tenant_id: str = Query(...),
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
) -> dict[str, Any]:
    verify_api_key(tenant_id, api_key, session)
    enforce_role(session, tenant_id, actor_id, ("viewer", "operator", "admin"))
    user = tenant_user_repo.get_user(session, tenant_id, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {
        "id": str(user.id),
        "email": user.email,
        "status": user.status,
        "role": user.role,
    }


@router.patch("/{user_id}")
async def update_tenant_user(
    user_id: str,
    body: TenantUserUpdateRequest,
    tenant_id: str = Query(...),
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
    request_meta=Depends(get_request_meta),
) -> dict[str, Any]:
    verify_api_key(tenant_id, api_key, session)
    enforce_role(session, tenant_id, actor_id, ADMIN_ROLES)
    user = tenant_user_repo.get_user(session, tenant_id, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    tenant_user_repo.update_user(
        session,
        user,
        email=body.email,
        role=body.role,
        status=body.status,
    )
    audit.record_audit(
        session=session,
        tenant_id=tenant_id,
        actor_type="api",
        actor_id=actor_id,
        action="tenant_user.update",
        resource_type="tenant_user",
        resource_id=str(user.id),
        metadata={
            "email_hash": audit.fingerprint(user.email, salt=tenant_id),
            "role": user.role,
            "status": user.status,
        },
        ip_address=request_meta.ip_address,
        user_agent=request_meta.user_agent,
        payload_hash=audit.hash_payload(body.model_dump()),
        correlation_id=request_meta.correlation_id,
    )
    return {
        "id": str(user.id),
        "email": user.email,
        "status": user.status,
        "role": user.role,
    }


@router.delete("/{user_id}")
async def delete_tenant_user(
    user_id: str,
    tenant_id: str = Query(...),
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
    request_meta=Depends(get_request_meta),
) -> dict[str, Any]:
    verify_api_key(tenant_id, api_key, session)
    enforce_role(session, tenant_id, actor_id, ADMIN_ROLES)
    user = tenant_user_repo.get_user(session, tenant_id, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    tenant_user_repo.delete_user(session, user)
    audit.record_audit(
        session=session,
        tenant_id=tenant_id,
        actor_type="api",
        actor_id=actor_id,
        action="tenant_user.delete",
        resource_type="tenant_user",
        resource_id=str(user.id),
        metadata={"email_hash": audit.fingerprint(user.email, salt=tenant_id)},
        ip_address=request_meta.ip_address,
        user_agent=request_meta.user_agent,
        payload_hash=audit.hash_payload({"user_id": user_id}),
        correlation_id=request_meta.correlation_id,
    )
    return {"status": "deleted", "id": str(user.id)}
