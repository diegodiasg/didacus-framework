from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from wa_runtime.db.models import Conversation
from wa_runtime.services.conversation_window import (
    WindowClosedError,
    apply_inbound_message,
    enforce_window,
    is_window_open,
)


def _conversation() -> Conversation:
    return Conversation(
        tenant_id=uuid.uuid4(),
        contact_id=uuid.uuid4(),
        phone_number_id=uuid.uuid4(),
    )


def test_inbound_extends_window() -> None:
    convo = _conversation()
    now = datetime.now(UTC)
    apply_inbound_message(convo, now=now)
    assert convo.last_inbound_at == now
    assert convo.window_expires_at == now + timedelta(hours=24)


def test_window_open_logic() -> None:
    convo = _conversation()
    assert not is_window_open(convo, now=datetime.now(UTC))
    now = datetime.now(UTC)
    apply_inbound_message(convo, now=now)
    assert is_window_open(convo, now=now + timedelta(hours=1))
    assert not is_window_open(convo, now=now + timedelta(hours=25))


def test_template_only_outside_window() -> None:
    convo = _conversation()
    now = datetime.now(UTC) - timedelta(hours=30)
    convo.window_expires_at = now
    with pytest.raises(WindowClosedError):
        enforce_window(convo, is_template=False, now=datetime.now(UTC))
    result = enforce_window(convo, is_template=True, now=datetime.now(UTC))
    assert result.allowed
