"""Idempotency helpers for webhook events."""

from __future__ import annotations

import hashlib
import json
from typing import Any


def derive_idempotency_key(payload: dict[str, Any]) -> str:
    message_id = _extract_first_message_id(payload)
    if message_id:
        return _sha256(message_id)
    status_id = _extract_first_status_id(payload)
    if status_id:
        return _sha256(status_id)
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return _sha256(raw)


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _extract_first_message_id(payload: dict[str, Any]) -> str | None:
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            messages = change.get("value", {}).get("messages", [])
            if messages:
                return messages[0].get("id")
    return None


def _extract_first_status_id(payload: dict[str, Any]) -> str | None:
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            statuses = change.get("value", {}).get("statuses", [])
            if statuses:
                return statuses[0].get("id")
    return None
