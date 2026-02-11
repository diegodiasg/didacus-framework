"""Replay a stored webhook event by ID."""

from __future__ import annotations

import sys

from wa_runtime.db.models import WebhookEvent
from wa_runtime.db.session import get_session
from wa_runtime.repos import webhook_events as webhook_repo
from wa_runtime.services.webhook_process import process_webhook_event


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("Usage: replay_webhook_event.py <event_id>")
    event_id = sys.argv[1]
    with get_session() as session:
        event = session.get(WebhookEvent, event_id)
        if not event:
            raise SystemExit("Webhook event not found")
        webhook_repo.reset_for_replay(session, event)
        process_webhook_event(session, event_id)


if __name__ == "__main__":
    main()
