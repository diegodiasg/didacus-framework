"""FastAPI application entrypoint."""

from __future__ import annotations

import time
import uuid

from fastapi import FastAPI, Request
from wa_runtime.logging import configure_logging, set_correlation_id
from wa_runtime.services import metrics

from apps.api.rate_limit import (
    RateLimiterError,
    RedisFixedWindowRateLimiter,
    extract_tenant_id,
    rpm_limit_for_path,
    should_rate_limit,
)
from apps.api.settings import ApiSettings

from .routes import (
    health,
    internal_audit,
    internal_dlq,
    internal_meta,
    internal_metrics,
    v1_agents,
    v1_assets,
    v1_flows,
    v1_media,
    v1_messages,
    v1_messages_any,
    v1_onboarding,
    v1_templates,
    v1_tenant_users,
    v1_tenants,
    v1_wabas,
    webhooks,
)

settings = ApiSettings()
configure_logging(settings.log_level)

app = FastAPI(title="WA Provider Framework", version="0.1.0")

_rate_limiter: RedisFixedWindowRateLimiter | None = None
if settings.rate_limit_enabled:
    try:
        import redis  # type: ignore

        _rate_limiter = RedisFixedWindowRateLimiter(redis.Redis.from_url(settings.redis_url))
    except Exception:
        # If enabled but misconfigured, surface as 503 at runtime.
        _rate_limiter = None


@app.middleware("http")
async def correlation_middleware(request: Request, call_next):
    correlation_id = request.headers.get("X-Correlation-Id", str(uuid.uuid4()))
    set_correlation_id(correlation_id)
    start = time.perf_counter()

    if settings.rate_limit_enabled and should_rate_limit(request.url.path):
        tenant_id = await extract_tenant_id(request)
        if tenant_id and _rate_limiter:
            rpm_limit = rpm_limit_for_path(settings, request.url.path)
            try:
                decision = _rate_limiter.hit(
                    tenant_id=tenant_id,
                    route_name=request.url.path,
                    rpm_limit=rpm_limit,
                )
                if not decision.allowed:
                    from fastapi.responses import JSONResponse

                    response = JSONResponse(
                        status_code=429, content={"detail": "Rate limit exceeded"}
                    )
                    response.headers["Retry-After"] = str(decision.retry_after_seconds)
                    response.headers["X-RateLimit-Limit"] = str(decision.limit)
                    response.headers["X-RateLimit-Remaining"] = str(decision.remaining)
                    response.headers["X-Correlation-Id"] = correlation_id
                    return response
            except RateLimiterError:
                # Fail-open: do not break production traffic if Redis is unavailable.
                pass
        elif tenant_id and not _rate_limiter:
            from fastapi.responses import JSONResponse

            response = JSONResponse(
                status_code=503,
                content={"detail": "Rate limiting unavailable"},
            )
            response.headers["X-Correlation-Id"] = correlation_id
            return response

    response = await call_next(request)
    duration = time.perf_counter() - start
    route = request.scope.get("route")
    path = route.path if route else request.url.path
    metrics.observe_http_request(request.method, path, response.status_code, duration)
    response.headers["X-Correlation-Id"] = correlation_id
    return response


app.include_router(health.router)
app.include_router(webhooks.router)
app.include_router(v1_messages.router)
app.include_router(v1_messages_any.router)
app.include_router(v1_flows.router)
app.include_router(v1_assets.router)
app.include_router(v1_media.router)
app.include_router(v1_templates.router)
app.include_router(v1_onboarding.router)
app.include_router(v1_tenant_users.router)
app.include_router(v1_tenants.router)
app.include_router(v1_wabas.router)
app.include_router(v1_agents.router)
app.include_router(internal_meta.router)
app.include_router(internal_audit.router)
app.include_router(internal_metrics.router)
app.include_router(internal_dlq.router)
