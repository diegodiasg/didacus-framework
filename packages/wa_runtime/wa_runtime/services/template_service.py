"""Template sync service."""

from __future__ import annotations

from typing import Any

from wa_core.apis.templates import TemplatesAPI
from wa_core.config import CoreSettings
from wa_core.http import HttpClient

from wa_runtime.repos import meta_credentials as credential_repo


class TemplateSyncError(Exception):
    """Raised when syncing templates with Meta fails."""


def _build_client(access_token: str, graph_base_url: str | None = None) -> HttpClient:
    settings = CoreSettings(
        access_token=access_token,
        graph_base_url=graph_base_url or CoreSettings().graph_base_url,
    )
    return HttpClient(settings)


async def create_template_async(
    session,
    tenant_id,
    waba_id: str,
    payload: dict[str, Any],
    graph_base_url: str | None = None,
) -> dict[str, Any]:
    token = credential_repo.get_active_token_for_tenant(session, tenant_id)
    if not token:
        raise TemplateSyncError("No active Meta access token for tenant")

    client = _build_client(token, graph_base_url)
    api = TemplatesAPI(client)
    try:
        response = await api.create_template(waba_id, payload)
    finally:
        await client.close()
    return response


async def list_templates_async(
    session,
    tenant_id,
    waba_id: str,
    graph_base_url: str | None = None,
) -> list[dict[str, Any]]:
    token = credential_repo.get_active_token_for_tenant(session, tenant_id)
    if not token:
        raise TemplateSyncError("No active Meta access token for tenant")

    client = _build_client(token, graph_base_url)
    api = TemplatesAPI(client)
    try:
        response = await api.list_templates(waba_id)
    finally:
        await client.close()

    if isinstance(response, dict) and "data" in response:
        data = response.get("data") or []
        return list(data)
    if isinstance(response, list):
        return response
    return []
