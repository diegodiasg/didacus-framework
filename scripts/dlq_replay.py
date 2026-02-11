"""Replay webhook events from DLQ state."""

from __future__ import annotations

import sys

from sqlalchemy import select
from wa_runtime.db.models import WebhookEvent
from wa_runtime.db.session import get_session
from wa_runtime.repos import webhook_events as webhook_repo

from apps.worker.tasks import process_webhook_event_dlq


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("Usage: dlq_replay.py <limit>")
    limit = int(sys.argv[1])

    event_ids: list[str] = []
    with get_session() as session:
        events = (
            session.execute(
                select(WebhookEvent)
                .where(WebhookEvent.processing_error.like("DLQ:%"))
                .order_by(WebhookEvent.received_at.desc())
                .limit(limit)
            )
            .scalars()
            .all()
        )
        for event in events:
            webhook_repo.reset_for_replay(session, event)
            event_ids.append(str(event.id))

    for event_id in event_ids:
        process_webhook_event_dlq.delay(event_id)


if __name__ == "__main__":
    main()
