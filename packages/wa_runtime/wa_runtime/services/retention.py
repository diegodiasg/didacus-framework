"""Data retention utilities."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import delete

from wa_runtime.db.models import AuditLog, Message, MessageStatusEvent, WebhookEvent

DEFAULT_DATA_RETENTION_DAYS = 90
DEFAULT_AUDIT_RETENTION_DAYS = 365


def purge_retention(
    session,
    *,
    data_retention_days: int = DEFAULT_DATA_RETENTION_DAYS,
    audit_retention_days: int = DEFAULT_AUDIT_RETENTION_DAYS,
) -> dict[str, int]:
    now = datetime.now(UTC)
    data_cutoff = now - timedelta(days=data_retention_days)
    audit_cutoff = now - timedelta(days=audit_retention_days)

    results: dict[str, int] = {}

    message_status_deleted = session.execute(
        delete(MessageStatusEvent).where(MessageStatusEvent.created_at < data_cutoff)
    ).rowcount
    results["message_status_events"] = int(message_status_deleted or 0)

    messages_deleted = session.execute(
        delete(Message).where(Message.created_at < data_cutoff)
    ).rowcount
    results["messages"] = int(messages_deleted or 0)

    webhook_deleted = session.execute(
        delete(WebhookEvent).where(WebhookEvent.received_at < data_cutoff)
    ).rowcount
    results["webhook_events"] = int(webhook_deleted or 0)

    audit_deleted = session.execute(
        delete(AuditLog).where(AuditLog.created_at < audit_cutoff)
    ).rowcount
    results["audit_logs"] = int(audit_deleted or 0)

    return results
