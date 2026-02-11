"""Message events query helpers for API polling consumers."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from wa_runtime.db.models import Contact, Conversation, Message
from wa_runtime.services import audit


def _mask_last4(value: str | None) -> str | None:
    if not value:
        return None
    digits = "".join(ch for ch in value if ch.isdigit())
    return digits[-4:] if digits else None


def _payload_preview(payload: dict[str, Any]) -> str | None:
    msg_type = payload.get("type")

    if msg_type == "text":
        text = payload.get("text")
        if isinstance(text, dict):
            body = text.get("body")
            if isinstance(body, str) and body.strip():
                return body.strip()

    if msg_type == "interactive":
        interactive = payload.get("interactive")
        if isinstance(interactive, dict):
            itype = interactive.get("type")
            if isinstance(itype, str):
                return f"interactive:{itype}"

    if msg_type == "reaction":
        reaction = payload.get("reaction")
        if isinstance(reaction, dict):
            emoji = reaction.get("emoji")
            if isinstance(emoji, str) and emoji.strip():
                return f"reaction:{emoji.strip()}"

    if msg_type in {"image", "video", "document"}:
        media = payload.get(msg_type)
        if isinstance(media, dict):
            caption = media.get("caption")
            if isinstance(caption, str) and caption.strip():
                return caption.strip()
            filename = media.get("filename")
            if isinstance(filename, str) and filename.strip():
                return filename.strip()

    if msg_type == "audio":
        audio = payload.get("audio")
        if isinstance(audio, dict) and audio.get("voice") is True:
            return "voice"
        return "audio"

    if msg_type == "location":
        location = payload.get("location")
        if isinstance(location, dict):
            name = location.get("name")
            if isinstance(name, str) and name.strip():
                return name.strip()
        return "location"

    if msg_type == "contacts":
        return "contacts"

    if msg_type == "sticker":
        return "sticker"

    return None


def list_message_events(
    session: Session,
    *,
    tenant_id: str,
    phone_number_id: str | None = None,
    wa_id: str | None = None,
    direction: str | None = None,
    message_type: str | None = None,
    since: datetime | None = None,
    limit: int = 50,
    include_payload: bool = False,
) -> dict[str, Any]:
    query = (
        select(Message, Contact.wa_id, Conversation.phone_number_id)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .join(Contact, Contact.id == Conversation.contact_id)
        .where(Message.tenant_id == tenant_id)
    )

    if phone_number_id:
        query = query.where(Conversation.phone_number_id == phone_number_id)
    if wa_id:
        query = query.where(Contact.wa_id == wa_id)
    if direction:
        query = query.where(Message.direction == direction)
    if message_type:
        query = query.where(Message.type == message_type)
    if since:
        query = query.where(Message.created_at > since)

    rows = (
        session.execute(query.order_by(Message.created_at.asc()).limit(limit))
        .all()
    )

    items: list[dict[str, Any]] = []
    next_since: str | None = None
    for message, contact_wa_id, conversation_phone_number_id in rows:
        created_at = message.created_at.isoformat() if message.created_at else None
        if created_at:
            next_since = created_at

        payload = message.payload_json if isinstance(message.payload_json, dict) else {}
        wa_id_str = str(contact_wa_id) if contact_wa_id is not None else None
        event: dict[str, Any] = {
            "id": str(message.id),
            "tenant_id": str(message.tenant_id),
            "conversation_id": str(message.conversation_id),
            "phone_number_id": (
                str(conversation_phone_number_id) if conversation_phone_number_id else None
            ),
            "direction": str(message.direction),
            "type": message.type,
            "meta_message_id": message.meta_message_id,
            "created_at": created_at,
            "preview": _payload_preview(payload),
            "contact": {
                "wa_id_hash": audit.fingerprint(wa_id_str, salt=tenant_id) if wa_id_str else None,
                "wa_id_last4": _mask_last4(wa_id_str),
            },
        }
        if include_payload:
            event["payload"] = payload
        items.append(event)

    return {"items": items, "next_since": next_since, "count": len(items)}
