from __future__ import annotations

from wa_runtime.services import metrics


def test_metrics_export_contains_expected_names() -> None:
    data = metrics.export_latest().decode("utf-8", errors="replace")
    assert "messages_total" in data
    assert "meta_api_errors_total" in data
    assert "webhook_process_duration_seconds" in data

