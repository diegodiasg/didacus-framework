"""Media API client (scaffold)."""

from __future__ import annotations

from wa_core.http import HttpClient
from wa_core.models.media import MediaUploadResponse


class MediaAPI:
    def __init__(self, client: HttpClient) -> None:
        self._client = client

    async def get_media(self, media_id: str) -> dict:
        return await self._client.request_json("GET", f"/{media_id}")

    async def upload_media(
        self,
        phone_number_id: str,
        *,
        file_bytes: bytes,
        mime_type: str,
        filename: str,
    ) -> MediaUploadResponse:
        data = {
            "messaging_product": "whatsapp",
            "type": mime_type,
        }
        files = {"file": (filename, file_bytes, mime_type)}
        payload = await self._client.request_json(
            "POST",
            f"/{phone_number_id}/media",
            data=data,
            files=files,
        )
        return MediaUploadResponse.model_validate(payload)
