"""Outbound multi-type message sending service with conversation window enforcement."""

from __future__ import annotations

from typing import Any

from wa_core.apis.messages import MessagesAPI
from wa_core.config import CoreSettings
from wa_core.http import HttpClient

from wa_runtime.db.models import MessageDirection
from wa_runtime.repos import contacts as contact_repo
from wa_runtime.repos import conversations as conversation_repo
from wa_runtime.repos import messages as message_repo
from wa_runtime.repos import meta_credentials as credential_repo
from wa_runtime.repos import phone_numbers as phone_repo
from wa_runtime.services import metrics
from wa_runtime.services.conversation_window import enforce_window


class MessageSendAnyError(Exception):
    """Raised when multi-type sending fails due to configuration or API errors."""


def _clean_str(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    return stripped or None


def _media_id_or_link(obj: dict[str, Any], label: str) -> tuple[str | None, str | None]:
    media_id = _clean_str(obj.get("id"))
    link = _clean_str(obj.get("link"))
    if (media_id is None) == (link is None):
        raise MessageSendAnyError(f"{label}: provide exactly one of 'id' or 'link'")
    return media_id, link


def _build_client(access_token: str, graph_base_url: str | None = None) -> HttpClient:
    settings = CoreSettings(
        access_token=access_token,
        graph_base_url=graph_base_url or CoreSettings().graph_base_url,
    )
    return HttpClient(settings)


def _ensure_tenant_phone_and_window(
    session,
    *,
    tenant_id,
    phone_number_id,
    to_wa_id: str,
):
    phone_number = phone_repo.get_by_id(session, phone_number_id)
    if not phone_number or str(phone_number.tenant_id) != str(tenant_id):
        raise MessageSendAnyError("Invalid phone number for tenant")

    contact = contact_repo.get_or_create_contact(session, tenant_id, phone_number_id, to_wa_id)
    conversation = conversation_repo.get_or_create_conversation(
        session, tenant_id, contact.id, phone_number_id
    )
    enforce_window(conversation, is_template=False)

    token = credential_repo.get_active_token_for_tenant(session, tenant_id)
    if not token:
        raise MessageSendAnyError("No active Meta access token for tenant")

    return phone_number, conversation, token


async def send_any_async(
    session,
    *,
    tenant_id,
    phone_number_id,
    to_wa_id: str,
    payload: dict[str, Any],
    reply_to_message_id: str | None = None,
    graph_base_url: str | None = None,
) -> dict[str, Any]:
    msg_type = payload.get("type")
    if not msg_type:
        raise MessageSendAnyError("Missing message type")

    phone_number, conversation, token = _ensure_tenant_phone_and_window(
        session,
        tenant_id=tenant_id,
        phone_number_id=phone_number_id,
        to_wa_id=to_wa_id,
    )

    client = _build_client(token, graph_base_url)
    api = MessagesAPI(client)
    try:
        if msg_type == "text":
            text = payload.get("text") or {}
            response = await api.send_text(
                phone_number.meta_phone_number_id,
                to_wa_id,
                text.get("body", ""),
                reply_to_message_id=reply_to_message_id,
                preview_url=text.get("preview_url"),
            )
            stored_payload: dict[str, Any] = {"text": text}
        elif msg_type == "location":
            loc = payload.get("location") or {}
            response = await api.send_location(
                phone_number.meta_phone_number_id,
                to_wa_id,
                latitude=float(loc["latitude"]),
                longitude=float(loc["longitude"]),
                name=loc.get("name"),
                address=loc.get("address"),
                reply_to_message_id=reply_to_message_id,
            )
            stored_payload = {"location": loc}
        elif msg_type == "image":
            img = payload.get("image") or {}
            media_id, link = _media_id_or_link(img, "image")
            response = await api.send_image(
                phone_number.meta_phone_number_id,
                to_wa_id,
                media_id=media_id,
                link=link,
                caption=img.get("caption"),
                reply_to_message_id=reply_to_message_id,
            )
            stored_payload = {"image": img}
        elif msg_type == "document":
            doc = payload.get("document") or {}
            media_id, link = _media_id_or_link(doc, "document")
            response = await api.send_document(
                phone_number.meta_phone_number_id,
                to_wa_id,
                media_id=media_id,
                link=link,
                caption=doc.get("caption"),
                filename=doc.get("filename"),
                reply_to_message_id=reply_to_message_id,
            )
            stored_payload = {"document": doc}
        elif msg_type == "video":
            vid = payload.get("video") or {}
            media_id, link = _media_id_or_link(vid, "video")
            response = await api.send_video(
                phone_number.meta_phone_number_id,
                to_wa_id,
                media_id=media_id,
                link=link,
                caption=vid.get("caption"),
                reply_to_message_id=reply_to_message_id,
            )
            stored_payload = {"video": vid}
        elif msg_type == "sticker":
            stk = payload.get("sticker") or {}
            media_id, link = _media_id_or_link(stk, "sticker")
            response = await api.send_sticker(
                phone_number.meta_phone_number_id,
                to_wa_id,
                media_id=media_id,
                link=link,
                reply_to_message_id=reply_to_message_id,
            )
            stored_payload = {"sticker": stk}
        elif msg_type == "audio":
            aud = payload.get("audio") or {}
            media_id, link = _media_id_or_link(aud, "audio")
            voice_raw = aud.get("voice")
            voice: bool | None
            if voice_raw is None:
                voice = None
            elif isinstance(voice_raw, bool):
                voice = voice_raw
            else:
                raise MessageSendAnyError("audio.voice must be boolean")
            response = await api.send_audio(
                phone_number.meta_phone_number_id,
                to_wa_id,
                media_id=media_id,
                link=link,
                voice=voice,
                reply_to_message_id=reply_to_message_id,
            )
            stored_payload = {"audio": aud}
        elif msg_type == "contacts":
            contacts = payload.get("contacts")
            if not isinstance(contacts, list) or not contacts:
                raise MessageSendAnyError("contacts: provide at least one contact")
            if len(contacts) > 257:
                raise MessageSendAnyError("contacts: maximum 257 contacts per message")
            response = await api.send_contacts(
                phone_number.meta_phone_number_id,
                to_wa_id,
                contacts,
                reply_to_message_id=reply_to_message_id,
            )
            stored_payload = {"contacts": contacts}
        elif msg_type == "reaction":
            if reply_to_message_id:
                raise MessageSendAnyError("reaction: reply_to_message_id is not allowed")
            reaction = payload.get("reaction")
            if not isinstance(reaction, dict):
                raise MessageSendAnyError("reaction: missing object")
            message_id = _clean_str(reaction.get("message_id"))
            emoji = _clean_str(reaction.get("emoji"))
            if message_id is None:
                raise MessageSendAnyError("reaction: 'message_id' must not be blank")
            if emoji is None:
                raise MessageSendAnyError("reaction: 'emoji' must not be blank")
            response = await api.send_reaction(
                phone_number.meta_phone_number_id,
                to_wa_id,
                message_id=message_id,
                emoji=emoji,
            )
            stored_payload = {"reaction": {"message_id": message_id, "emoji": emoji}}
        elif msg_type == "interactive":
            interactive = payload.get("interactive") or {}
            response = await api.send_interactive(
                phone_number.meta_phone_number_id,
                to_wa_id,
                interactive,
                reply_to_message_id=reply_to_message_id,
            )
            stored_payload = {"interactive": interactive}
        else:
            raise MessageSendAnyError(f"Unsupported message type: {msg_type}")
    finally:
        await client.close()

    meta_message_id = response.messages[0].id if response.messages else None
    stored: dict[str, Any] = {
        "to": to_wa_id,
        "type": msg_type,
        **stored_payload,
    }
    if reply_to_message_id:
        stored["context"] = {"message_id": reply_to_message_id}

    message_repo.get_or_create_message_by_meta_id(
        session,
        tenant_id,
        conversation.id,
        meta_message_id,
        MessageDirection.OUTBOUND,
        msg_type,
        stored,
    )
    metrics.inc_message_total(direction="outbound", message_type=str(msg_type))
    return response.model_dump()
