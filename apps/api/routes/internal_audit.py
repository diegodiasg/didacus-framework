"""Internal audit endpoints (scaffold)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import select
from wa_runtime.db.models import AuditLog

from apps.api.settings import ApiSettings

from .deps import get_db

router = APIRouter(prefix="/internal/audit", tags=["internal"])
settings = ApiSettings()


@router.get("")
async def list_audit_logs(
    tenant_id: str = Query(...),
    limit: int = Query(default=50, le=200),
    session=Depends(get_db),
    internal_token: str | None = Header(default=None, alias="X-Internal-Token"),
):
    if not settings.internal_api_token:
        raise HTTPException(status_code=503, detail="Internal token not configured")
    if internal_token != settings.internal_api_token:
        raise HTTPException(status_code=401, detail="Unauthorized")

    logs = (
        session.execute(
            select(AuditLog)
            .where(AuditLog.tenant_id == tenant_id)
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": str(log.id),
            "tenant_id": str(log.tenant_id),
            "actor_type": log.actor_type,
            "actor_id": log.actor_id,
            "action": log.action,
            "resource_type": log.resource_type,
            "resource_id": log.resource_id,
            "phone_number_id": str(log.phone_number_id)
            if log.phone_number_id
            else None,
            "template_id": str(log.template_id) if log.template_id else None,
            "ip_address": log.ip_address,
            "user_agent": log.user_agent,
            "payload_hash": log.payload_hash,
            "correlation_id": log.correlation_id,
            "metadata": log.metadata_json,
            "created_at": log.created_at,
        }
        for log in logs
    ]
