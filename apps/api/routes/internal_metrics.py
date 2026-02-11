"""Internal metrics endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Header, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST
from wa_runtime.services import metrics

from apps.api.settings import ApiSettings

router = APIRouter(prefix="/internal", tags=["internal"])
settings = ApiSettings()


@router.get("/metrics")
async def get_metrics(
    internal_token: str | None = Header(default=None, alias="X-Internal-Token"),
):
    if not settings.internal_api_token:
        raise HTTPException(status_code=503, detail="Internal token not configured")
    if internal_token != settings.internal_api_token:
        raise HTTPException(status_code=401, detail="Unauthorized")
    data = metrics.export_latest()
    return Response(content=data, media_type=CONTENT_TYPE_LATEST)
