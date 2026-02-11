"""Tenant management endpoints (scaffold)."""

from __future__ import annotations

import secrets
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException
from wa_runtime.repos import tenants as tenant_repo
from wa_runtime.services import audit

from apps.api.settings import ApiSettings

from .deps import enforce_role, get_db, get_request_meta, require_actor_id, verify_api_key
from .deps import hash_api_key as _hash_api_key

router = APIRouter(prefix="/v1/tenants", tags=["tenants"])
settings = ApiSettings()


@router.post("/{tenant_id}/rotate_api_key")
async def rotate_api_key(
    tenant_id: str,
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
    request_meta=Depends(get_request_meta),
) -> dict[str, Any]:
    verify_api_key(tenant_id, api_key, session)
    enforce_role(session, tenant_id, actor_id, ("admin",))

    try:
        tenant_uuid = uuid.UUID(tenant_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid tenant_id") from exc

    tenant = tenant_repo.get_by_id(session, tenant_uuid)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    new_api_key = secrets.token_urlsafe(32)
    new_hash = _hash_api_key(tenant_id, new_api_key)
    tenant_repo.set_api_key_hash(session, tenant, new_hash)

    audit.record_audit(
        session=session,
        tenant_id=tenant_id,
        actor_type="api",
        actor_id=actor_id,
        action="tenant.api_key.rotate",
        resource_type="tenant",
        resource_id=tenant_id,
        metadata={"rotated": True},
        ip_address=request_meta.ip_address,
        user_agent=request_meta.user_agent,
        payload_hash=None,
        correlation_id=request_meta.correlation_id,
    )

    # Return the new API key exactly once.
    return {"api_key": new_api_key}
