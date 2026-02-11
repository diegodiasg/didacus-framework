"""Celery tasks."""

from __future__ import annotations

import asyncio
import time

from celery import shared_task
from wa_runtime.db.session import get_session
from wa_runtime.services import meta_health, metrics, retention
from wa_runtime.services.webhook_process import process_webhook_event as process_event

from apps.worker.settings import WorkerSettings

settings = WorkerSettings()


@shared_task(name="process_webhook_event")
def process_webhook_event(event_id: str) -> None:
    with get_session() as session:
        process_event(session, event_id)


@shared_task(name="meta_health_check")
def meta_health_check(tenant_id: str | None = None) -> None:
    with get_session() as session:
        asyncio.run(
            meta_health.check_tokens_async(
                session=session,
                graph_base_url=settings.meta_graph_base_url,
                app_id=settings.meta_app_id,
                app_secret=settings.meta_app_secret,
                tenant_id=tenant_id,
                alert_webhook_url=settings.alert_webhook_url,
            )
        )


@shared_task(name="retention_purge")
def retention_purge() -> None:
    with get_session() as session:
        retention.purge_retention(
            session=session,
            data_retention_days=settings.data_retention_days,
            audit_retention_days=settings.audit_retention_days,
        )


@shared_task(
    name="process_webhook_event_dlq",
    bind=True,
    max_retries=5,
    default_retry_delay=60,
    acks_late=True,
    soft_time_limit=settings.webhook_task_soft_time_limit,
    time_limit=settings.webhook_task_time_limit,
)
def process_webhook_event_dlq(self, event_id: str) -> None:
    start = time.perf_counter()
    try:
        with get_session() as session:
            process_event(session, event_id)
        metrics.observe_webhook_process_duration(
            status="success",
            duration_seconds=time.perf_counter() - start,
        )
    except Exception as exc:
        from datetime import UTC, datetime

        from sqlalchemy import text

        retries = int(getattr(self.request, "retries", 0))
        if self.request.retries >= self.max_retries:
            with get_session() as session:
                session.execute(
                    text(
                        "UPDATE webhook_events "
                        "SET processing_error = :err, processed_at = :ts, dlq_at = :ts, "
                        "retry_count = :retry_count "
                        "WHERE id = :id"
                    ),
                    {
                        "err": f"DLQ: {exc}",
                        "ts": datetime.now(UTC),
                        "retry_count": retries,
                        "id": event_id,
                    },
                )
            metrics.observe_webhook_process_duration(
                status="dlq",
                duration_seconds=time.perf_counter() - start,
            )
            metrics.inc_webhook_dlq()
            return
        # Best-effort: track retry_count for operations visibility (do not mark processed_at).
        with get_session() as session:
            session.execute(
                text("UPDATE webhook_events SET retry_count = :retry_count WHERE id = :id"),
                {"retry_count": retries + 1, "id": event_id},
            )
        metrics.observe_webhook_process_duration(
            status="error",
            duration_seconds=time.perf_counter() - start,
        )
        raise self.retry(exc=exc) from exc
