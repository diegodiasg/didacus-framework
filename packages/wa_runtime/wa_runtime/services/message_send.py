"""Outbound message sending service with conversation window enforcement."""

from __future__ import annotations

import asyncio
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
from wa_runtime.services import audit, metrics
from wa_runtime.services.conversation_window import enforce_window


class MessageSendError(Exception):
    """Raised when sending fails due to configuration or API errors."""


def _build_client(access_token: str, graph_base_url: str | None = None) -> HttpClient:
    settings = CoreSettings(
        access_token=access_token,
        graph_base_url=graph_base_url or CoreSettings().graph_base_url,
    )
    return HttpClient(settings)


async def send_text_async(
    session,
    tenant_id,
    phone_number_id,
    to_wa_id: str,
    body: str,
    graph_base_url: str | None = None,
) -> dict[str, Any]:
    phone_number = phone_repo.get_by_id(session, phone_number_id)
    if not phone_number or str(phone_number.tenant_id) != str(tenant_id):
        raise MessageSendError("Invalid phone number for tenant")

    contact = contact_repo.get_or_create_contact(session, tenant_id, phone_number_id, to_wa_id)
    conversation = conversation_repo.get_or_create_conversation(
        session, tenant_id, contact.id, phone_number_id
    )
    enforce_window(conversation, is_template=False)

    token = credential_repo.get_active_token_for_tenant(session, tenant_id)
    if not token:
        raise MessageSendError("No active Meta access token for tenant")

    client = _build_client(token, graph_base_url)
    api = MessagesAPI(client)
    try:
        response = await api.send_text(phone_number.meta_phone_number_id, to_wa_id, body)
    finally:
        await client.close()

    meta_message_id = response.messages[0].id if response.messages else None
    message_repo.get_or_create_message_by_meta_id(
        session,
        tenant_id,
        conversation.id,
        meta_message_id,
        MessageDirection.OUTBOUND,
        "text",
        {"text": body},
    )
    metrics.inc_message_total(direction="outbound", message_type="text")
    return response.model_dump()


async def send_template_async(
    session,
    tenant_id,
    phone_number_id,
    to_wa_id: str,
    template_name: str,
    language_code: str,
    components: list[dict] | None = None,
    graph_base_url: str | None = None,
) -> dict[str, Any]:
    phone_number = phone_repo.get_by_id(session, phone_number_id)
    if not phone_number or str(phone_number.tenant_id) != str(tenant_id):
        raise MessageSendError("Invalid phone number for tenant")

    contact = contact_repo.get_or_create_contact(session, tenant_id, phone_number_id, to_wa_id)
    conversation = conversation_repo.get_or_create_conversation(
        session, tenant_id, contact.id, phone_number_id
    )
    enforce_window(conversation, is_template=True)

    token = credential_repo.get_active_token_for_tenant(session, tenant_id)
    if not token:
        raise MessageSendError("No active Meta access token for tenant")

    client = _build_client(token, graph_base_url)
    api = MessagesAPI(client)
    try:
        response = await api.send_template(
            phone_number.meta_phone_number_id, to_wa_id, template_name, language_code, components
        )
    finally:
        await client.close()

    meta_message_id = response.messages[0].id if response.messages else None
    message_repo.get_or_create_message_by_meta_id(
        session,
        tenant_id,
        conversation.id,
        meta_message_id,
        MessageDirection.OUTBOUND,
        "template",
        {"template": template_name},
    )
    metrics.inc_message_total(direction="outbound", message_type="template")
    return response.model_dump()


def send_text(*args, **kwargs):
    return asyncio.run(send_text_async(*args, **kwargs))


def send_template(*args, **kwargs):
    return asyncio.run(send_template_async(*args, **kwargs))


def audit_message_action(
    session,
    tenant_id,
    actor_id: str | None,
    action: str,
    phone_number_id,
    metadata: dict,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
    payload_hash: str | None = None,
    correlation_id: str | None = None,
) -> None:
    audit.record_audit(
        session=session,
        tenant_id=tenant_id,
        actor_type="api",
        actor_id=actor_id,
        action=action,
        resource_type="message",
        resource_id=None,
        phone_number_id=phone_number_id,
        metadata=metadata,
        ip_address=ip_address,
        user_agent=user_agent,
        payload_hash=payload_hash,
        correlation_id=correlation_id,
    )
