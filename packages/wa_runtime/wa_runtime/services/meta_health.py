"""Meta token health checks."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import httpx
from sqlalchemy import select

from wa_runtime.db.models import MetaCredential
from wa_runtime.logging import get_logger
from wa_runtime.repos import meta_credentials as credential_repo
from wa_runtime.services import metrics

logger = get_logger(__name__)


class MetaHealthError(Exception):
    """Raised for Meta health check failures."""


def _utc_now() -> datetime:
    return datetime.now(UTC)


async def validate_token(
    access_token: str,
    graph_base_url: str,
    app_id: str | None = None,
    app_secret: str | None = None,
) -> dict[str, Any]:
    async with httpx.AsyncClient(base_url=graph_base_url, timeout=10.0) as client:
        if app_id and app_secret:
            app_token = f"{app_id}|{app_secret}"
            response = await client.get(
                "/debug_token",
                params={
                    "input_token": access_token,
                    "access_token": app_token,
                },
            )
            if response.is_error:
                return {"status": "error", "error": response.text}
            data = response.json().get("data", {})
            is_valid = data.get("is_valid") is True
            expires_at = data.get("expires_at")
            return {
                "status": "valid" if is_valid else "invalid",
                "expires_at": expires_at,
                "raw": data,
            }

        response = await client.get(
            "/me",
            params={"fields": "id"},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if response.is_error:
            return {"status": "invalid", "error": response.text}
        return {"status": "valid", "expires_at": None, "raw": response.json()}


async def check_tokens_async(
    session,
    graph_base_url: str,
    app_id: str | None = None,
    app_secret: str | None = None,
    tenant_id: str | None = None,
    alert_webhook_url: str | None = None,
) -> dict[str, Any]:
    query = select(MetaCredential).where(MetaCredential.is_active.is_(True))
    if tenant_id:
        query = query.where(MetaCredential.tenant_id == tenant_id)

    credentials = session.execute(query).scalars().all()
    results: list[dict[str, Any]] = []
    failures = 0

    for credential in credentials:
        access_token = credential_repo.decrypt_access_token(credential)
        outcome = await validate_token(
            access_token=access_token,
            graph_base_url=graph_base_url,
            app_id=app_id,
            app_secret=app_secret,
        )
        status = outcome.get("status", "error")
        credential.token_status = status
        credential.last_validated_at = _utc_now()
        expires_at = outcome.get("expires_at")
        if isinstance(expires_at, int):
            credential.token_expires_at = datetime.fromtimestamp(expires_at, tz=UTC)
        session.add(credential)

        if status != "valid":
            failures += 1
        metrics.inc_meta_token_check(status)

        results.append(
            {
                "id": str(credential.id),
                "tenant_id": str(credential.tenant_id),
                "status": status,
                "expires_at": credential.token_expires_at,
                "last_validated_at": credential.last_validated_at,
            }
        )

    if failures and alert_webhook_url:
        await _send_alert(alert_webhook_url, failures, len(results))

    return {"total": len(results), "failures": failures, "results": results}


async def _send_alert(alert_webhook_url: str, failures: int, total: int) -> None:
    payload = {
        "type": "meta_token_health",
        "failures": failures,
        "total": total,
        "timestamp": _utc_now().isoformat(),
    }
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            await client.post(alert_webhook_url, json=payload)
    except Exception:
        logger.warning("Failed to send alert webhook")
