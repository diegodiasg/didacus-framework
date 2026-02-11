# Observability & Reliability (Scaffold)

## Metrics (Prometheus)

Prometheus metrics are exposed at:
- `GET /internal/metrics` (requires `X-Internal-Token`)

Key metrics:
- `http_requests_total` (labels: method, path, status)
- `http_request_duration_seconds` (labels: method, path)
- `webhook_events_received_total`
- `webhook_events_enqueued_total`
- `webhook_events_processed_total`
- `webhook_events_dlq_total`
- `webhook_process_duration_seconds` (labels: status)
- `messages_total` (labels: direction, type)
- `meta_api_errors_total` (labels: operation, status_code)
- `meta_token_health_checks_total`

Note: `/healthz` still returns a lightweight snapshot for quick checks.

## OpenTelemetry (TODO)

OpenTelemetry tracing/metrics is not wired yet. Add OTEL exporters once infrastructure is ready.

## DLQ

- Failed webhook processing is retried via Celery task `process_webhook_event_dlq`.
- After 5 failures, the event is marked with `processing_error = "DLQ: ..."`.

## Replay

- Script `scripts/replay_webhook_event.py` can reprocess stored events by ID.
- Script `scripts/dlq_replay.py` requeues DLQ events.
- Primary operation is via internal endpoints:
  - `GET /internal/dlq`
  - `POST /internal/dlq/{event_id}/replay`

## Correlation IDs

- `X-Correlation-Id` is propagated by middleware and included in logs.
