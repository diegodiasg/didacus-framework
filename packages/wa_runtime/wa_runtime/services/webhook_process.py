"""Process webhook events into domain models."""

from __future__ import annotations

import os
from datetime import UTC, datetime

from pydantic import ValidationError
from sqlalchemy import select

from wa_runtime.db.models import MessageDirection, WebhookEvent
from wa_runtime.domain.webhooks import TemplateStatusBatch
from wa_runtime.logging import get_logger
from wa_runtime.repos import contacts as contact_repo
from wa_runtime.repos import conversations as conversation_repo
from wa_runtime.repos import messages as message_repo
from wa_runtime.repos import phone_numbers as phone_repo
from wa_runtime.repos import templates as template_repo
from wa_runtime.repos import webhook_events as webhook_repo
from wa_runtime.services import agent_dispatch, flow_engine, message_ack, metrics
from wa_runtime.services.conversation_window import apply_inbound_message

logger = get_logger(__name__)


def _canonical_message_text(message: dict) -> str | None:
    msg_type = message.get("type")
    if msg_type == "text":
        text = message.get("text")
        if isinstance(text, dict):
            body = text.get("body")
            if isinstance(body, str) and body.strip():
                return body
        return None

    if msg_type == "interactive":
        interactive = message.get("interactive")
        if isinstance(interactive, dict):
            itype = interactive.get("type")
            if itype == "button_reply":
                br = interactive.get("button_reply")
                if isinstance(br, dict):
                    title = br.get("title")
                    if isinstance(title, str) and title.strip():
                        return title
                    bid = br.get("id")
                    if isinstance(bid, str) and bid.strip():
                        return bid
            if itype == "list_reply":
                lr = interactive.get("list_reply")
                if isinstance(lr, dict):
                    title = lr.get("title")
                    if isinstance(title, str) and title.strip():
                        return title
                    lid = lr.get("id")
                    if isinstance(lid, str) and lid.strip():
                        return lid
        return None

    if msg_type == "button":
        button = message.get("button")
        if isinstance(button, dict):
            text = button.get("text")
            if isinstance(text, str) and text.strip():
                return text
            payload = button.get("payload")
            if isinstance(payload, str) and payload.strip():
                return payload
        return None

    if msg_type == "location":
        loc = message.get("location")
        if isinstance(loc, dict):
            name = loc.get("name")
            address = loc.get("address")
            parts = [p for p in (name, address) if isinstance(p, str) and p.strip()]
            if parts:
                return " | ".join(parts)
        return None

    if msg_type in {"image", "video", "document"}:
        obj = message.get(msg_type)
        if isinstance(obj, dict):
            caption = obj.get("caption")
            if isinstance(caption, str) and caption.strip():
                return caption
            filename = obj.get("filename")
            if isinstance(filename, str) and filename.strip():
                return filename
        return None

    if msg_type == "audio":
        audio = message.get("audio")
        if isinstance(audio, dict) and audio.get("voice") is True:
            return "voice"
        return "audio"

    if msg_type == "contacts":
        return "contact_card"

    if msg_type == "reaction":
        reaction = message.get("reaction")
        if isinstance(reaction, dict):
            emoji = reaction.get("emoji")
            if isinstance(emoji, str) and emoji.strip():
                return f"reaction:{emoji}"
        return "reaction"

    if msg_type == "sticker":
        return "sticker"

    return None


def _truthy_env(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "y", "on"}


def _parse_unix_ts(ts: object) -> datetime | None:
    if ts is None:
        return None
    try:
        return datetime.fromtimestamp(int(str(ts)), tz=UTC)
    except (TypeError, ValueError):
        return None


def process_webhook_event(session, event_id: str) -> None:
    event = session.execute(
        select(WebhookEvent).where(WebhookEvent.id == event_id)
    ).scalar_one_or_none()
    if not event:
        logger.warning("Webhook event not found", extra={"event_id": event_id})
        return
    if event.processed_at:
        return

    try:
        payload = event.raw_payload
        for entry in payload.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})
                metadata = value.get("metadata", {})
                meta_phone_number_id = metadata.get("phone_number_id")
                phone_number = (
                    phone_repo.get_by_meta_phone_number_id(
                        session, meta_phone_number_id
                    )
                    if meta_phone_number_id
                    else None
                )
                if not phone_number:
                    logger.warning(
                        "Unknown phone number",
                        extra={"meta_phone_number_id": meta_phone_number_id},
                    )
                    continue

                tenant_id = event.tenant_id or phone_number.tenant_id

                for message in value.get("messages", []):
                    normalized_text = _canonical_message_text(message)
                    if normalized_text:
                        message = dict(message)
                        message["normalized_text"] = normalized_text

                    wa_id = message.get("from")
                    if not wa_id:
                        continue
                    contact = contact_repo.get_or_create_contact(
                        session, tenant_id, phone_number.id, wa_id
                    )
                    conversation = conversation_repo.get_or_create_conversation(
                        session, tenant_id, contact.id, phone_number.id
                    )
                    apply_inbound_message(conversation)
                    message_repo.get_or_create_message_by_meta_id(
                        session,
                        tenant_id,
                        conversation.id,
                        message.get("id"),
                        MessageDirection.INBOUND,
                        message.get("type", "unknown"),
                        message,
                    )
                    metrics.inc_message_total(
                        direction="inbound",
                        message_type=str(message.get("type", "unknown")),
                    )

                    if message.get("id") and _truthy_env("AUTO_MARK_READ", default="true"):
                        max_age_days = int(os.getenv("MARK_READ_MAX_AGE_DAYS", "30"))
                        message_ack.mark_read_best_effort(
                            session,
                            tenant_id=tenant_id,
                            phone_number_id=phone_number.id,
                            message_id=message["id"],
                            message_timestamp=_parse_unix_ts(message.get("timestamp")),
                            max_age_days=max_age_days,
                        )

                    if conversation.current_flow_run_id:
                        flow_engine.advance_flow(session, conversation, message)

                    agent_dispatch.dispatch_agent_if_enabled(
                        session=session,
                        conversation=conversation,
                        contact=contact,
                        inbound_message=message,
                    )

                for status in value.get("statuses", []):
                    meta_message_id = status.get("id")
                    recipient_id = status.get("recipient_id")
                    if not recipient_id:
                        continue
                    contact = contact_repo.get_or_create_contact(
                        session, tenant_id, phone_number.id, recipient_id
                    )
                    conversation = conversation_repo.get_or_create_conversation(
                        session, tenant_id, contact.id, phone_number.id
                    )
                    message = message_repo.get_or_create_message_by_meta_id(
                        session,
                        tenant_id,
                        conversation.id,
                        meta_message_id,
                        MessageDirection.OUTBOUND,
                        status.get("type", "status"),
                        status,
                    )
                    message_repo.add_status_event(
                        session, message.id, status.get("status", "unknown"), status
                    )

                templates_payload = (
                    value.get("message_templates")
                    or value.get("message_template_updates")
                    or value.get("message_template_status_update")
                    or value.get("templates")
                )
                if templates_payload:
                    if isinstance(templates_payload, dict):
                        templates = [templates_payload]
                    else:
                        templates = list(templates_payload)
                    try:
                        batch = TemplateStatusBatch.model_validate(
                            {"message_templates": templates}
                        )
                    except ValidationError as exc:
                        logger.warning(
                            "Invalid template status update payload",
                            extra={"errors": len(exc.errors())},
                        )
                        continue
                    for template in batch.templates:
                        if not template.name:
                            continue
                        template_repo.upsert_template(
                            session=session,
                            tenant_id=tenant_id,
                            name=template.name,
                            language=template.language_code,
                            status=template.status,
                            category=template.category,
                            components=template.components,
                            meta_template_id=template.id,
                            payload=template.model_dump(),
                        )

        webhook_repo.mark_webhook_processed(session, event)
        metrics.inc_webhook_processed(success=True)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Failed to process webhook", extra={"event_id": event_id})
        webhook_repo.mark_webhook_processed(session, event, error=str(exc))
        metrics.inc_webhook_processed(success=False)
        raise
