# DLQ & Replay

## DLQ processing

Webhook processing is handled by the Celery task `process_webhook_event_dlq`.
It retries failures up to 5 times. After that, it marks `webhook_events.processing_error`
with a `DLQ:` prefix.

## Replay

- Primary (recommended):
  - `GET /internal/dlq` (requires `X-Internal-Token`)
  - `POST /internal/dlq/{event_id}/replay` (requires `X-Internal-Token`)
- Use `scripts/replay_webhook_event.py <event_id>` to replay a specific event.
- Use `scripts/dlq_replay.py <limit>` to requeue recent DLQ events.
