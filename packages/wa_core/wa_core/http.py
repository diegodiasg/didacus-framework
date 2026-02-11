"""Async HTTP client with retry/backoff."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx

from .config import CoreSettings
from .errors import WaApiError, WaCoreError


class HttpClient:
    def __init__(self, settings: CoreSettings) -> None:
        self._settings = settings
        self._client = httpx.AsyncClient(
            base_url=self._settings.graph_base_url,
            timeout=self._settings.timeout_seconds,
            headers={
                "Authorization": f"Bearer {self._settings.access_token}",
                "User-Agent": self._settings.user_agent,
            },
        )

    async def request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        last_exc: Exception | None = None
        for attempt in range(self._settings.max_retries + 1):
            try:
                response = await self._client.request(method, url, **kwargs)
                if response.status_code >= 500 and attempt < self._settings.max_retries:
                    await asyncio.sleep(self._settings.backoff_seconds * (2**attempt))
                    continue
                if response.is_error:
                    payload = None
                    try:
                        payload = response.json()
                    except ValueError:
                        payload = {"error": response.text}
                    raise WaApiError(response.status_code, "WhatsApp API error", payload)
                return response
            except httpx.RequestError as exc:  # network errors
                last_exc = exc
                if attempt >= self._settings.max_retries:
                    break
                await asyncio.sleep(self._settings.backoff_seconds * (2**attempt))
        raise WaCoreError(f"Request failed after retries: {last_exc}")

    async def request_json(self, method: str, url: str, **kwargs: Any) -> dict:
        response = await self.request(method, url, **kwargs)
        try:
            return response.json()
        except ValueError as exc:
            raise WaCoreError(f"Invalid JSON response: {exc}") from exc

    async def close(self) -> None:
        await self._client.aclose()
