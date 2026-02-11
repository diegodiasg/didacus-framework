"""Webhook endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from wa_runtime.services import metrics
from wa_runtime.services.webhook_ingest import WebhookVerificationError, ingest_webhook

from apps.api.settings import ApiSettings
from apps.worker.tasks import process_webhook_event_dlq

from .deps import get_db

router = APIRouter(prefix="/webhooks", tags=["webhooks"])
settings = ApiSettings()


@router.get("/meta")
async def verify_webhook(request: Request):
    params = request.query_params
    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge")

    if mode == "subscribe" and token and token == settings.webhook_verify_token:
        if challenge and challenge.isdigit():
            return int(challenge)
        return challenge or ""
    raise HTTPException(status_code=403, detail="Webhook verification failed")


@router.post("/meta")
async def receive_webhook(request: Request, session=Depends(get_db)):
    raw_body = await request.body()
    try:
        payload = await request.json()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"Invalid JSON: {exc}") from exc

    signature = request.headers.get("X-Hub-Signature-256")
    try:
        event, inserted = ingest_webhook(
            session,
            payload=payload,
            raw_body=raw_body,
            signature=signature,
            app_secret=settings.meta_app_secret,
        )
    except WebhookVerificationError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    if inserted:
        process_webhook_event_dlq.delay(str(event.id))
        metrics.inc_webhook_enqueued()

    return {"status": "ok"}
