"""Asset sync service (WABA + phone numbers)."""

from __future__ import annotations

from typing import Any

from wa_core.apis.phone_numbers import PhoneNumbersAPI
from wa_core.config import CoreSettings
from wa_core.http import HttpClient

from wa_runtime.repos import meta_credentials as credential_repo
from wa_runtime.repos import phone_numbers as phone_repo
from wa_runtime.repos import wabas as waba_repo


class AssetSyncError(Exception):
    """Raised when asset sync fails."""


def _build_client(access_token: str, graph_base_url: str | None = None) -> HttpClient:
    settings = CoreSettings(
        access_token=access_token,
        graph_base_url=graph_base_url or CoreSettings().graph_base_url,
    )
    return HttpClient(settings)


async def sync_phone_numbers_async(
    session,
    tenant_id,
    meta_waba_id: str,
    graph_base_url: str | None = None,
) -> dict[str, Any]:
    token = credential_repo.get_active_token_for_tenant(session, tenant_id)
    if not token:
        raise AssetSyncError("No active Meta access token for tenant")

    waba = waba_repo.get_or_create_waba(session, tenant_id, meta_waba_id)

    client = _build_client(token, graph_base_url)
    api = PhoneNumbersAPI(client)
    try:
        response = await api.list_phone_numbers(meta_waba_id)
    finally:
        await client.close()

    numbers = response.get("data", []) if isinstance(response, dict) else response
    synced = 0
    for item in numbers or []:
        phone_repo.get_or_create_phone_number(
            session=session,
            tenant_id=tenant_id,
            waba_id=waba.id,
            meta_phone_number_id=str(item.get("id")),
            display_phone_number=item.get("display_phone_number"),
        )
        synced += 1

    return {"synced": synced, "total": len(numbers or [])}
