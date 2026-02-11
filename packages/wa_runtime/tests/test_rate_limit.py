from __future__ import annotations

from fastapi.testclient import TestClient

from apps.api import main as api_main
from apps.api.rate_limit import RedisFixedWindowRateLimiter


class _FakeRedis:
    def __init__(self) -> None:
        self._counters: dict[str, int] = {}

    def incr(self, key: str) -> int:
        self._counters[key] = self._counters.get(key, 0) + 1
        return self._counters[key]

    def expire(self, key: str, ttl_seconds: int) -> bool:  # noqa: ARG002
        return True


def test_rate_limiting_returns_429_after_limit(monkeypatch) -> None:
    # Enable limiter at runtime and inject a fake Redis-backed limiter.
    original_enabled = api_main.settings.rate_limit_enabled
    original_rpm = api_main.settings.rate_limit_rpm_default
    original_limiter = api_main._rate_limiter

    try:
        monkeypatch.setattr(api_main.settings, "rate_limit_enabled", True)
        monkeypatch.setattr(api_main.settings, "rate_limit_rpm_default", 1)
        api_main._rate_limiter = RedisFixedWindowRateLimiter(_FakeRedis())

        client = TestClient(api_main.app)

        url = (
            "/v1/assets/status?"
            "tenant_id=00000000-0000-0000-0000-000000000000&"
            "meta_waba_id=waba_123"
        )
        first = client.get(url)
        # Under the limit, the request reaches the route and fails auth (expected).
        assert first.status_code in {401, 403, 404, 422}

        second = client.get(url)
        assert second.status_code == 429, second.text
        assert second.json()["detail"] == "Rate limit exceeded"
        assert "Retry-After" in second.headers
        assert "X-RateLimit-Limit" in second.headers
        assert "X-RateLimit-Remaining" in second.headers
    finally:
        api_main.settings.rate_limit_enabled = original_enabled
        api_main.settings.rate_limit_rpm_default = original_rpm
        api_main._rate_limiter = original_limiter
