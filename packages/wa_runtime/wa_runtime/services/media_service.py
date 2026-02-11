"""Media upload/download service."""

from __future__ import annotations

import hashlib
from typing import Any

from wa_core.apis.media import MediaAPI
from wa_core.config import CoreSettings
from wa_core.http import HttpClient

from wa_runtime.repos import media_objects as media_repo
from wa_runtime.repos import meta_credentials as credential_repo
from wa_runtime.repos import phone_numbers as phone_repo


class MediaServiceError(Exception):
    """Raised when media operations fail due to configuration or API errors."""


def _build_client(access_token: str, graph_base_url: str | None = None) -> HttpClient:
    settings = CoreSettings(
        access_token=access_token,
        graph_base_url=graph_base_url or CoreSettings().graph_base_url,
    )
    return HttpClient(settings)


async def upload_media_async(
    session,
    *,
    tenant_id,
    phone_number_id,
    file_bytes: bytes,
    mime_type: str,
    filename: str,
    graph_base_url: str | None = None,
) -> dict[str, Any]:
    phone_number = phone_repo.get_by_id(session, phone_number_id)
    if not phone_number or str(phone_number.tenant_id) != str(tenant_id):
        raise MediaServiceError("Invalid phone number for tenant")

    token = credential_repo.get_active_token_for_tenant(session, tenant_id)
    if not token:
        raise MediaServiceError("No active Meta access token for tenant")

    sha256 = hashlib.sha256(file_bytes).hexdigest()
    size_bytes = len(file_bytes)

    client = _build_client(token, graph_base_url)
    api = MediaAPI(client)
    try:
        response = await api.upload_media(
            phone_number.meta_phone_number_id,
            file_bytes=file_bytes,
            mime_type=mime_type,
            filename=filename,
        )
    finally:
        await client.close()

    media_repo.get_or_create_media_object(
        session,
        tenant_id=tenant_id,
        phone_number_id=phone_number.id,
        meta_media_id=response.id,
        mime_type=mime_type,
        sha256=sha256,
        size_bytes=size_bytes,
        original_filename=filename,
    )

    return {
        "media_id": response.id,
        "mime_type": mime_type,
        "sha256": sha256,
        "size_bytes": size_bytes,
        "original_filename": filename,
    }

