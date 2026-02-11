"""HTTP client utilities for didacus CLI."""

from __future__ import annotations

from typing import Any

import httpx

from wa_cli.context import RuntimeContext


class ApiError(Exception):
    """Raised for non-success API responses."""

    def __init__(self, status_code: int, detail: Any) -> None:
        super().__init__(f"HTTP {status_code}: {detail}")
        self.status_code = status_code
        self.detail = detail


class ApiClient:
    def __init__(self, ctx: RuntimeContext) -> None:
        self._ctx = ctx
        self._client = httpx.Client(base_url=ctx.base_url, timeout=ctx.timeout_seconds)

    def close(self) -> None:
        self._client.close()

    def _headers(self, *, include_auth: bool, include_internal: bool) -> dict[str, str]:
        headers: dict[str, str] = {}
        if include_auth:
            if self._ctx.api_key:
                headers["X-API-Key"] = self._ctx.api_key
            if self._ctx.actor_id:
                headers["X-Actor-Id"] = self._ctx.actor_id
        if include_internal and self._ctx.internal_token:
            headers["X-Internal-Token"] = self._ctx.internal_token
        return headers

    def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
        include_auth: bool = True,
        include_internal: bool = False,
    ) -> httpx.Response:
        response = self._client.request(
            method=method,
            url=path,
            params=params,
            json=json_body,
            data=data,
            files=files,
            headers=self._headers(include_auth=include_auth, include_internal=include_internal),
        )
        if response.is_error:
            detail: Any
            try:
                payload = response.json()
                detail = payload.get("detail", payload)
            except ValueError:
                detail = response.text
            raise ApiError(response.status_code, detail)
        return response

    def request_json(self, method: str, path: str, **kwargs: Any) -> Any:
        response = self.request(method, path, **kwargs)
        if not response.content:
            return {}
        return response.json()

