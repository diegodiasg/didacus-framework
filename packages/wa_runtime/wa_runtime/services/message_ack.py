"""Message acknowledgements (read receipts, etc.)."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

from wa_core.apis.messages import MessagesAPI
from wa_core.config import CoreSettings
from wa_core.http import HttpClient

from wa_runtime.logging import get_logger
from wa_runtime.repos import meta_credentials as credential_repo
from wa_runtime.repos import phone_numbers as phone_repo

logger = get_logger(__name__)


class MessageAckError(Exception):
    """Raised when message acknowledgement fails due to configuration or API errors."""


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _build_client(access_token: str, graph_base_url: str | None = None) -> HttpClient:
    settings = CoreSettings(
        access_token=access_token,
        graph_base_url=graph_base_url or CoreSettings().graph_base_url,
    )
    return HttpClient(settings)


async def mark_read_async(
    session,
    *,
    tenant_id,
    phone_number_id,
    message_id: str,
    typing_indicator_type: str | None = None,
    graph_base_url: str | None = None,
) -> dict[str, Any]:
    phone_number = phone_repo.get_by_id(session, phone_number_id)
    if not phone_number or str(phone_number.tenant_id) != str(tenant_id):
        raise MessageAckError("Invalid phone number for tenant")

    token = credential_repo.get_active_token_for_tenant(session, tenant_id)
    if not token:
        raise MessageAckError("No active Meta access token for tenant")

    client = _build_client(token, graph_base_url)
    api = MessagesAPI(client)
    try:
        response = await api.mark_read(
            phone_number.meta_phone_number_id,
            message_id,
            typing_indicator_type=typing_indicator_type,
        )
        return response.model_dump()
    finally:
        await client.close()


def mark_read(*args, **kwargs):
    return asyncio.run(mark_read_async(*args, **kwargs))


def mark_read_best_effort(
    session,
    *,
    tenant_id,
    phone_number_id,
    message_id: str,
    message_timestamp: datetime | None = None,
    max_age_days: int = 30,
) -> None:
    if message_timestamp:
        # Only acknowledge reads within the recommended window (defaults to 30d).
        ts = message_timestamp
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=UTC)
        if _utc_now() - ts > timedelta(days=max_age_days):
            return
    try:
        mark_read(
            session,
            tenant_id=tenant_id,
            phone_number_id=phone_number_id,
            message_id=message_id,
        )
    except Exception as exc:  # noqa: BLE001
        # Best effort: do not break webhook processing due to ack issues.
        logger.warning("Failed to mark read", extra={"error": str(exc)[:200]})
