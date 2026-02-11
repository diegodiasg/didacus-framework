"""Message repository."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from wa_runtime.db.models import Message, MessageDirection, MessageStatusEvent


def get_or_create_message_by_meta_id(
    session: Session,
    tenant_id,
    conversation_id,
    meta_message_id: str | None,
    direction: MessageDirection,
    message_type: str,
    payload: dict,
) -> Message:
    if meta_message_id:
        existing = session.execute(
            select(Message).where(Message.meta_message_id == meta_message_id)
        ).scalar_one_or_none()
        if existing:
            return existing
    message = Message(
        tenant_id=tenant_id,
        conversation_id=conversation_id,
        direction=direction,
        meta_message_id=meta_message_id,
        type=message_type,
        payload_json=payload,
    )
    session.add(message)
    session.flush()
    return message


def add_status_event(
    session: Session, message_id, status: str, payload: dict
) -> MessageStatusEvent:
    event = MessageStatusEvent(
        message_id=message_id, status=status, payload_json=payload
    )
    session.add(event)
    session.flush()
    return event
