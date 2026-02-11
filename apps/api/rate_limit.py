"""Tenant-scoped rate limiting (Redis-backed).

Fixed-window per-minute limiter:
- key: rl:{tenant_id}:{route_name}:{epoch_min}
- TTL: 120s
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass

from fastapi import Request


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    limit: int
    remaining: int
    retry_after_seconds: int


class RateLimiterError(RuntimeError):
    """Raised when rate limiting fails (Redis unavailable, etc.)."""


class RedisFixedWindowRateLimiter:
    def __init__(self, redis_client) -> None:
        self._redis = redis_client

    def hit(self, *, tenant_id: str, route_name: str, rpm_limit: int) -> RateLimitDecision:
        if rpm_limit <= 0:
            return RateLimitDecision(
                allowed=True, limit=rpm_limit, remaining=0, retry_after_seconds=0
            )

        now = int(time.time())
        epoch_min = now // 60
        key = f"rl:{tenant_id}:{route_name}:{epoch_min}"

        try:
            current = int(self._redis.incr(key))
            if current == 1:
                # Keep two windows to survive small clock skew and to allow retry_after.
                self._redis.expire(key, 120)
        except Exception as exc:  # noqa: BLE001
            raise RateLimiterError(str(exc)) from exc

        allowed = current <= rpm_limit
        remaining = max(0, rpm_limit - current)
        retry_after = 0 if allowed else max(1, 60 - (now % 60))
        return RateLimitDecision(
            allowed=allowed,
            limit=rpm_limit,
            remaining=remaining,
            retry_after_seconds=retry_after,
        )


def rpm_limit_for_path(settings, path: str) -> int:
    # Keep cardinality low: match only a few high-cost routes explicitly.
    if path == "/v1/messages/send_any":
        return settings.rate_limit_rpm_send_any
    if path == "/v1/media/upload":
        return settings.rate_limit_rpm_media_upload
    if path.startswith("/v1/templates"):
        return settings.rate_limit_rpm_templates
    return settings.rate_limit_rpm_default


def should_rate_limit(path: str) -> bool:
    if path.startswith("/webhooks"):
        return False
    if path.startswith("/internal"):
        return False
    if path == "/healthz":
        return False
    return path.startswith("/v1/")


async def extract_tenant_id(request: Request) -> str | None:
    # Query param first (common for GET endpoints).
    q_tenant = request.query_params.get("tenant_id")
    if q_tenant:
        return q_tenant

    path = request.url.path
    parts = path.strip("/").split("/")
    if len(parts) >= 3 and parts[0] == "v1" and parts[1] == "tenants":
        # /v1/tenants/{tenant_id}/...
        return parts[2]

    # JSON body (common for POST/PATCH).
    ctype = request.headers.get("content-type", "")
    if request.method in {"POST", "PATCH", "PUT"} and "application/json" in ctype:
        try:
            raw = await request.body()
            if not raw:
                return None
            data = json.loads(raw)
            if isinstance(data, dict) and isinstance(data.get("tenant_id"), str):
                return data["tenant_id"]
        except Exception:  # noqa: BLE001
            return None

    # Multipart form (media upload, etc.). Parsing is safe: Starlette caches form data.
    if request.method == "POST" and "multipart/form-data" in ctype:
        try:
            form = await request.form()
        except Exception:  # noqa: BLE001
            return None
        tenant = form.get("tenant_id")
        if isinstance(tenant, str) and tenant:
            return tenant

    return None

