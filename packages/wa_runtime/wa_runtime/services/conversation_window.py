"""Conversation window rules (24h)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from wa_runtime.db.models import Conversation


class WindowClosedError(Exception):
    """Raised when attempting to send a non-template message outside the 24h window."""


@dataclass
class WindowCheckResult:
    allowed: bool
    window_expires_at: datetime | None


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def apply_inbound_message(conversation: Conversation, now: datetime | None = None) -> None:
    current_time = _to_utc(now) if now else datetime.now(UTC)
    conversation.last_inbound_at = current_time
    conversation.window_expires_at = current_time + timedelta(hours=24)


def is_window_open(conversation: Conversation, now: datetime | None = None) -> bool:
    current_time = _to_utc(now) if now else datetime.now(UTC)
    if conversation.window_expires_at is None:
        return False
    return current_time <= _to_utc(conversation.window_expires_at)


def enforce_window(
    conversation: Conversation, is_template: bool, now: datetime | None = None
) -> WindowCheckResult:
    if is_template:
        return WindowCheckResult(True, conversation.window_expires_at)
    if is_window_open(conversation, now=now):
        return WindowCheckResult(True, conversation.window_expires_at)
    raise WindowClosedError("Conversation window closed. Use template messages.")
