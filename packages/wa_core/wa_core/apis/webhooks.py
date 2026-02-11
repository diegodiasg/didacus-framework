"""Webhook verification helper."""

from __future__ import annotations

import hashlib
import hmac


class WebhookVerifier:
    def __init__(self, app_secret: str) -> None:
        self._app_secret = app_secret.encode("utf-8")

    def verify(self, payload: bytes, signature_header: str | None) -> bool:
        if not signature_header:
            return False
        if not signature_header.startswith("sha256="):
            return False
        signature = signature_header.split("=", 1)[1]
        expected = hmac.new(self._app_secret, payload, hashlib.sha256).hexdigest()
        return hmac.compare_digest(signature, expected)
