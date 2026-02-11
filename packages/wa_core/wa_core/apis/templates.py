"""Templates API client (scaffold)."""

from __future__ import annotations

from wa_core.http import HttpClient


class TemplatesAPI:
    def __init__(self, client: HttpClient) -> None:
        self._client = client

    async def list_templates(self, waba_id: str) -> dict:
        return await self._client.request_json("GET", f"/{waba_id}/message_templates")

    async def create_template(self, waba_id: str, payload: dict) -> dict:
        return await self._client.request_json(
            "POST", f"/{waba_id}/message_templates", json=payload
        )

    async def update_template(self, template_id: str, payload: dict) -> dict:
        return await self._client.request_json("POST", f"/{template_id}", json=payload)
