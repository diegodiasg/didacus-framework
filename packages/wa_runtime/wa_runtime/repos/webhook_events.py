"""Webhook event repository."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from wa_runtime.db.models import WebhookEvent


def insert_webhook_event(
    session: Session,
    idempotency_key: str,
    payload: dict[str, Any],
    tenant_id=None,
) -> tuple[WebhookEvent, bool]:
    event = WebhookEvent(
        idempotency_key=idempotency_key,
        raw_payload=payload,
        tenant_id=tenant_id,
        received_at=datetime.utcnow(),
    )
    session.add(event)
    try:
        session.flush()
        return event, True
    except IntegrityError:
        session.rollback()
        existing = session.execute(
            select(WebhookEvent).where(WebhookEvent.idempotency_key == idempotency_key)
        ).scalar_one()
        return existing, False


def mark_webhook_processed(
    session: Session, event: WebhookEvent, error: str | None = None
) -> None:
    event.processed_at = datetime.utcnow()
    event.processing_error = error
    session.add(event)


def list_dlq_events(
    session: Session,
    *,
    tenant_id: str | None = None,
    limit: int = 50,
) -> list[WebhookEvent]:
    query = select(WebhookEvent).where(WebhookEvent.processing_error.like("DLQ:%"))
    if tenant_id:
        query = query.where(WebhookEvent.tenant_id == tenant_id)
    result = session.execute(
        query.order_by(
            WebhookEvent.dlq_at.desc().nullslast(),
            WebhookEvent.received_at.desc(),
        ).limit(limit)
    ).scalars()
    return list(result.all())


def reset_for_replay(session: Session, event: WebhookEvent) -> WebhookEvent:
    # Allow reprocessing by clearing processed state. Idempotency is handled downstream.
    event.processed_at = None
    event.processing_error = None
    event.dlq_at = None
    session.add(event)
    session.flush()
    return event


def increment_retry_count(session: Session, event: WebhookEvent) -> WebhookEvent:
    event.retry_count = int(event.retry_count or 0) + 1
    session.add(event)
    session.flush()
    return event
