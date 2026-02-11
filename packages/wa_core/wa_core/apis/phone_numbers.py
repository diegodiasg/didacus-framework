"""Phone numbers API client (scaffold)."""

from __future__ import annotations

from wa_core.http import HttpClient


class PhoneNumbersAPI:
    def __init__(self, client: HttpClient) -> None:
        self._client = client

    async def list_phone_numbers(self, waba_id: str) -> dict:
        return await self._client.request_json("GET", f"/{waba_id}/phone_numbers")
