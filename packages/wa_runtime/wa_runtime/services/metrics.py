"""Metrics helpers (Prometheus + lightweight snapshot)."""

from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass

from prometheus_client import Counter as PromCounter
from prometheus_client import Histogram, generate_latest


@dataclass
class Counter:
    value: int = 0

    def inc(self, amount: int = 1) -> None:
        self.value += amount


@dataclass
class Timer:
    total_seconds: float = 0.0
    count: int = 0

    def observe(self, duration: float) -> None:
        self.total_seconds += duration
        self.count += 1

    @property
    def avg(self) -> float:
        return self.total_seconds / self.count if self.count else 0.0


_counters: defaultdict[str, Counter] = defaultdict(Counter)
_timers: defaultdict[str, Timer] = defaultdict(Timer)


HTTP_REQUESTS_TOTAL = PromCounter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status"],
)
HTTP_REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "path"],
)

WEBHOOK_EVENTS_RECEIVED = PromCounter(
    "webhook_events_received_total",
    "Webhook events received",
    ["result"],
)
WEBHOOK_EVENTS_ENQUEUED = PromCounter(
    "webhook_events_enqueued_total",
    "Webhook events enqueued",
)
WEBHOOK_EVENTS_PROCESSED = PromCounter(
    "webhook_events_processed_total",
    "Webhook events processed",
    ["status"],
)
WEBHOOK_EVENTS_DLQ = PromCounter(
    "webhook_events_dlq_total",
    "Webhook events sent to DLQ",
)

MESSAGES_TOTAL = PromCounter(
    "messages_total",
    "Messages processed (inbound/outbound)",
    ["direction", "type"],
)

META_API_ERRORS_TOTAL = PromCounter(
    "meta_api_errors_total",
    "Meta API errors by operation and status code",
    ["operation", "status_code"],
)

WEBHOOK_PROCESS_DURATION = Histogram(
    "webhook_process_duration_seconds",
    "Webhook processing duration in seconds (worker task)",
    ["status"],
)

META_TOKEN_CHECKS = PromCounter(
    "meta_token_health_checks_total",
    "Meta token health checks",
    ["status"],
)


def counter(name: str) -> Counter:
    return _counters[name]


def timer(name: str) -> Timer:
    return _timers[name]


def observe_http_request(method: str, path: str, status_code: int, duration: float) -> None:
    HTTP_REQUESTS_TOTAL.labels(method, path, str(status_code)).inc()
    HTTP_REQUEST_DURATION.labels(method, path).observe(duration)
    counter("http_requests_total").inc()
    timer("http_request_duration_seconds").observe(duration)


def inc_webhook_received(inserted: bool) -> None:
    WEBHOOK_EVENTS_RECEIVED.labels("inserted" if inserted else "deduped").inc()


def inc_webhook_enqueued() -> None:
    WEBHOOK_EVENTS_ENQUEUED.inc()


def inc_webhook_processed(success: bool) -> None:
    WEBHOOK_EVENTS_PROCESSED.labels("success" if success else "error").inc()


def inc_webhook_dlq() -> None:
    WEBHOOK_EVENTS_DLQ.inc()


def inc_meta_token_check(status: str) -> None:
    META_TOKEN_CHECKS.labels(status).inc()


def inc_message_total(*, direction: str, message_type: str) -> None:
    # Keep label cardinality bounded: `direction` is enum-like, `message_type` is WhatsApp type.
    msg_type = (message_type or "unknown").strip() or "unknown"
    MESSAGES_TOTAL.labels(direction, msg_type).inc()


def inc_meta_api_error(*, operation: str, status_code: int | str) -> None:
    META_API_ERRORS_TOTAL.labels(operation, str(status_code)).inc()


def observe_webhook_process_duration(*, status: str, duration_seconds: float) -> None:
    WEBHOOK_PROCESS_DURATION.labels(status).observe(duration_seconds)


def snapshot() -> dict:
    return {
        "counters": {name: c.value for name, c in _counters.items()},
        "timers": {name: {"count": t.count, "avg": t.avg} for name, t in _timers.items()},
    }


def export_latest() -> bytes:
    return generate_latest()


class timed:
    def __init__(self, name: str) -> None:
        self._name = name
        self._start = 0.0

    def __enter__(self):
        self._start = time.perf_counter()
        return self

    def __exit__(self, exc_type, exc, tb):
        duration = time.perf_counter() - self._start
        timer(self._name).observe(duration)


def reset_local_metrics() -> None:
    _counters.clear()
    _timers.clear()
