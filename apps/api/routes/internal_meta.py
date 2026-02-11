"""Internal Meta health endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from wa_runtime.services import meta_health

from apps.api.settings import ApiSettings

from .deps import get_db

router = APIRouter(prefix="/internal/meta", tags=["internal"])
settings = ApiSettings()


@router.get("/health")
async def meta_health_check(
    tenant_id: str | None = Query(default=None),
    session=Depends(get_db),
    internal_token: str | None = Header(default=None, alias="X-Internal-Token"),
):
    if not settings.internal_api_token:
        raise HTTPException(status_code=503, detail="Internal token not configured")
    if internal_token != settings.internal_api_token:
        raise HTTPException(status_code=401, detail="Unauthorized")

    result = await meta_health.check_tokens_async(
        session=session,
        graph_base_url=settings.meta_graph_base_url,
        app_id=settings.meta_app_id,
        app_secret=settings.meta_app_secret,
        tenant_id=tenant_id,
        alert_webhook_url=settings.alert_webhook_url,
    )
    return result
