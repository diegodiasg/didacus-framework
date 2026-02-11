"""Internal DLQ inspection and replay endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from wa_runtime.db.models import WebhookEvent
from wa_runtime.repos import webhook_events as webhook_repo
from wa_runtime.services import audit

from apps.api.settings import ApiSettings
from apps.worker.tasks import process_webhook_event_dlq

from .deps import get_db

router = APIRouter(prefix="/internal/dlq", tags=["internal"])
settings = ApiSettings()


def _require_internal_token(internal_token: str | None) -> None:
    if not settings.internal_api_token:
        raise HTTPException(status_code=503, detail="Internal token not configured")
    if internal_token != settings.internal_api_token:
        raise HTTPException(status_code=401, detail="Unauthorized")


@router.get("")
async def list_dlq(
    tenant_id: str | None = Query(default=None),
    limit: int = Query(default=50, le=200),
    session=Depends(get_db),
    internal_token: str | None = Header(default=None, alias="X-Internal-Token"),
):
    _require_internal_token(internal_token)
    events = webhook_repo.list_dlq_events(session, tenant_id=tenant_id, limit=limit)
    return [
        {
            "id": str(e.id),
            "tenant_id": str(e.tenant_id) if e.tenant_id else None,
            "received_at": e.received_at,
            "dlq_at": e.dlq_at,
            "retry_count": int(e.retry_count or 0),
            "processing_error": e.processing_error,
        }
        for e in events
    ]


@router.post("/{event_id}/replay")
async def replay_dlq_event(
    event_id: str,
    session=Depends(get_db),
    internal_token: str | None = Header(default=None, alias="X-Internal-Token"),
    internal_actor_id: str | None = Header(default=None, alias="X-Internal-Actor-Id"),
):
    _require_internal_token(internal_token)
    event = session.get(WebhookEvent, event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Webhook event not found")

    webhook_repo.increment_retry_count(session, event)
    webhook_repo.reset_for_replay(session, event)

    # Re-enqueue processing; idempotency will prevent duplicate side effects.
    process_webhook_event_dlq.delay(str(event.id))

    if event.tenant_id:
        audit.record_audit(
            session=session,
            tenant_id=str(event.tenant_id),
            actor_type="internal",
            actor_id=internal_actor_id,
            action="dlq.replay",
            resource_type="webhook_event",
            resource_id=str(event.id),
            metadata={"retry_count": int(event.retry_count or 0)},
            payload_hash=None,
        )

    return {"status": "enqueued", "event_id": str(event.id)}

