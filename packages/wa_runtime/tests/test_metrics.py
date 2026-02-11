from __future__ import annotations

from wa_runtime.services import metrics


def test_observe_http_request_updates_snapshot() -> None:
    metrics.reset_local_metrics()
    metrics.observe_http_request("GET", "/healthz", 200, 0.05)
    snapshot = metrics.snapshot()
    assert snapshot["counters"]["http_requests_total"] == 1
    timer = snapshot["timers"]["http_request_duration_seconds"]
    assert timer["count"] == 1
