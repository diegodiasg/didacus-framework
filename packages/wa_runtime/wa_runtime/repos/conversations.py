"""Conversation repository."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from wa_runtime.db.models import Conversation, ConversationStatus


def get_or_create_conversation(
    session: Session, tenant_id, contact_id, phone_number_id
) -> Conversation:
    conversation = session.execute(
        select(Conversation).where(
            Conversation.tenant_id == tenant_id,
            Conversation.contact_id == contact_id,
            Conversation.phone_number_id == phone_number_id,
        )
    ).scalar_one_or_none()
    if conversation:
        return conversation
    conversation = Conversation(
        tenant_id=tenant_id,
        contact_id=contact_id,
        phone_number_id=phone_number_id,
        status=ConversationStatus.ACTIVE,
    )
    session.add(conversation)
    session.flush()
    return conversation
