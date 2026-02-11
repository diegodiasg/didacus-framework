"""Health endpoint."""

from fastapi import APIRouter
from wa_runtime.services import metrics

router = APIRouter()


@router.get("/healthz")
async def healthz():
    return {"status": "ok", "metrics": metrics.snapshot()}
