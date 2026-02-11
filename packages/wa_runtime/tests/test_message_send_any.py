from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime

import httpx
import pytest
import respx
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from wa_runtime.db.base import Base
from wa_runtime.db.models import Message, MetaCredential, PhoneNumber, Tenant, Waba
from wa_runtime.repos import contacts as contact_repo
from wa_runtime.repos import conversations as conversation_repo
from wa_runtime.services import message_send_any
from wa_runtime.services.conversation_window import WindowClosedError, apply_inbound_message


def _make_session():
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    return SessionLocal()


@pytest.mark.asyncio
async def test_send_any_blocks_when_window_closed() -> None:
    session = _make_session()
    tenant = Tenant(id=uuid.uuid4(), name="Tenant")
    waba = Waba(id=uuid.uuid4(), tenant_id=tenant.id, meta_waba_id="waba_123")
    phone = PhoneNumber(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        waba_id=waba.id,
        meta_phone_number_id="pn_123",
    )
    cred = MetaCredential(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        waba_id=waba.id,
        access_token_ciphertext="token",
        is_active=True,
        token_status="unknown",
    )
    session.add_all([tenant, waba, phone, cred])
    session.commit()

    with pytest.raises(WindowClosedError):
        await message_send_any.send_any_async(
            session,
            tenant_id=tenant.id,
            phone_number_id=phone.id,
            to_wa_id="5511999999999",
            payload={"type": "text", "text": {"body": "hi"}},
            graph_base_url="https://graph.example",
        )


@pytest.mark.asyncio
@respx.mock
async def test_send_any_sends_image_with_reply_and_persists() -> None:
    session = _make_session()
    tenant = Tenant(id=uuid.uuid4(), name="Tenant")
    waba = Waba(id=uuid.uuid4(), tenant_id=tenant.id, meta_waba_id="waba_123")
    phone = PhoneNumber(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        waba_id=waba.id,
        meta_phone_number_id="pn_123",
    )
    cred = MetaCredential(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        waba_id=waba.id,
        access_token_ciphertext="token",
        is_active=True,
        token_status="unknown",
    )
    session.add_all([tenant, waba, phone, cred])
    session.commit()

    contact = contact_repo.get_or_create_contact(session, tenant.id, phone.id, "5511999999999")
    conversation = conversation_repo.get_or_create_conversation(
        session, tenant.id, contact.id, phone.id
    )
    apply_inbound_message(conversation, now=datetime.now(UTC))
    session.commit()

    route = respx.post("https://graph.example/pn_123/messages").mock(
        return_value=httpx.Response(
            200,
            json={"messaging_product": "whatsapp", "messages": [{"id": "wamid.1"}]},
        )
    )

    resp = await message_send_any.send_any_async(
        session,
        tenant_id=tenant.id,
        phone_number_id=phone.id,
        to_wa_id="5511999999999",
        reply_to_message_id="wamid.reply",
        payload={
            "type": "image",
            "image": {"link": "https://example.com/img.jpg", "caption": "cap"},
        },
        graph_base_url="https://graph.example",
    )
    assert resp["messages"][0]["id"] == "wamid.1"
    assert route.called

    payload = json.loads(route.calls[0].request.content)
    assert payload["context"]["message_id"] == "wamid.reply"
    assert payload["type"] == "image"
    assert payload["image"]["link"] == "https://example.com/img.jpg"

    stored = session.query(Message).count()
    assert stored == 1


@pytest.mark.asyncio
@respx.mock
async def test_send_any_sends_audio_and_persists() -> None:
    session = _make_session()
    tenant = Tenant(id=uuid.uuid4(), name="Tenant")
    waba = Waba(id=uuid.uuid4(), tenant_id=tenant.id, meta_waba_id="waba_123")
    phone = PhoneNumber(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        waba_id=waba.id,
        meta_phone_number_id="pn_123",
    )
    cred = MetaCredential(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        waba_id=waba.id,
        access_token_ciphertext="token",
        is_active=True,
        token_status="unknown",
    )
    session.add_all([tenant, waba, phone, cred])
    session.commit()

    contact = contact_repo.get_or_create_contact(session, tenant.id, phone.id, "5511999999999")
    conversation = conversation_repo.get_or_create_conversation(
        session, tenant.id, contact.id, phone.id
    )
    apply_inbound_message(conversation, now=datetime.now(UTC))
    session.commit()

    route = respx.post("https://graph.example/pn_123/messages").mock(
        return_value=httpx.Response(
            200,
            json={"messaging_product": "whatsapp", "messages": [{"id": "wamid.1"}]},
        )
    )

    resp = await message_send_any.send_any_async(
        session,
        tenant_id=tenant.id,
        phone_number_id=phone.id,
        to_wa_id="5511999999999",
        payload={"type": "audio", "audio": {"id": "media123", "voice": True}},
        graph_base_url="https://graph.example",
    )
    assert resp["messages"][0]["id"] == "wamid.1"
    assert route.called

    payload = json.loads(route.calls[0].request.content)
    assert payload["type"] == "audio"
    assert payload["audio"]["id"] == "media123"
    assert payload["audio"]["voice"] is True

    stored = session.query(Message).one()
    assert stored.type == "audio"


@pytest.mark.asyncio
@respx.mock
async def test_send_any_sends_contacts_and_persists() -> None:
    session = _make_session()
    tenant = Tenant(id=uuid.uuid4(), name="Tenant")
    waba = Waba(id=uuid.uuid4(), tenant_id=tenant.id, meta_waba_id="waba_123")
    phone = PhoneNumber(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        waba_id=waba.id,
        meta_phone_number_id="pn_123",
    )
    cred = MetaCredential(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        waba_id=waba.id,
        access_token_ciphertext="token",
        is_active=True,
        token_status="unknown",
    )
    session.add_all([tenant, waba, phone, cred])
    session.commit()

    contact = contact_repo.get_or_create_contact(session, tenant.id, phone.id, "5511999999999")
    conversation = conversation_repo.get_or_create_conversation(
        session, tenant.id, contact.id, phone.id
    )
    apply_inbound_message(conversation, now=datetime.now(UTC))
    session.commit()

    route = respx.post("https://graph.example/pn_123/messages").mock(
        return_value=httpx.Response(
            200,
            json={"messaging_product": "whatsapp", "messages": [{"id": "wamid.1"}]},
        )
    )

    resp = await message_send_any.send_any_async(
        session,
        tenant_id=tenant.id,
        phone_number_id=phone.id,
        to_wa_id="5511999999999",
        payload={
            "type": "contacts",
            "contacts": [
                {
                    "name": {"formatted_name": "Barbara", "first_name": "Barbara"},
                    "phones": [{"phone": "+5511"}],
                }
            ],
        },
        graph_base_url="https://graph.example",
    )
    assert resp["messages"][0]["id"] == "wamid.1"
    assert route.called

    payload = json.loads(route.calls[0].request.content)
    assert payload["type"] == "contacts"
    assert payload["contacts"][0]["name"]["formatted_name"] == "Barbara"

    stored = session.query(Message).one()
    assert stored.type == "contacts"


@pytest.mark.asyncio
@respx.mock
async def test_send_any_sends_reaction_and_persists() -> None:
    session = _make_session()
    tenant = Tenant(id=uuid.uuid4(), name="Tenant")
    waba = Waba(id=uuid.uuid4(), tenant_id=tenant.id, meta_waba_id="waba_123")
    phone = PhoneNumber(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        waba_id=waba.id,
        meta_phone_number_id="pn_123",
    )
    cred = MetaCredential(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        waba_id=waba.id,
        access_token_ciphertext="token",
        is_active=True,
        token_status="unknown",
    )
    session.add_all([tenant, waba, phone, cred])
    session.commit()

    contact = contact_repo.get_or_create_contact(session, tenant.id, phone.id, "5511999999999")
    conversation = conversation_repo.get_or_create_conversation(
        session, tenant.id, contact.id, phone.id
    )
    apply_inbound_message(conversation, now=datetime.now(UTC))
    session.commit()

    route = respx.post("https://graph.example/pn_123/messages").mock(
        return_value=httpx.Response(
            200,
            json={"messaging_product": "whatsapp", "messages": [{"id": "wamid.1"}]},
        )
    )

    resp = await message_send_any.send_any_async(
        session,
        tenant_id=tenant.id,
        phone_number_id=phone.id,
        to_wa_id="5511999999999",
        payload={"type": "reaction", "reaction": {"message_id": "wamid.target", "emoji": "😀"}},
        graph_base_url="https://graph.example",
    )
    assert resp["messages"][0]["id"] == "wamid.1"
    assert route.called

    payload = json.loads(route.calls[0].request.content)
    assert payload["type"] == "reaction"
    assert payload["reaction"]["message_id"] == "wamid.target"
    assert payload["reaction"]["emoji"] == "😀"

    stored = session.query(Message).one()
    assert stored.type == "reaction"


@pytest.mark.asyncio
async def test_send_any_reaction_rejects_reply_to_message_id() -> None:
    session = _make_session()
    tenant = Tenant(id=uuid.uuid4(), name="Tenant")
    waba = Waba(id=uuid.uuid4(), tenant_id=tenant.id, meta_waba_id="waba_123")
    phone = PhoneNumber(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        waba_id=waba.id,
        meta_phone_number_id="pn_123",
    )
    cred = MetaCredential(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        waba_id=waba.id,
        access_token_ciphertext="token",
        is_active=True,
        token_status="unknown",
    )
    session.add_all([tenant, waba, phone, cred])
    session.commit()

    contact = contact_repo.get_or_create_contact(session, tenant.id, phone.id, "5511999999999")
    conversation = conversation_repo.get_or_create_conversation(
        session, tenant.id, contact.id, phone.id
    )
    apply_inbound_message(conversation, now=datetime.now(UTC))
    session.commit()

    with pytest.raises(message_send_any.MessageSendAnyError):
        await message_send_any.send_any_async(
            session,
            tenant_id=tenant.id,
            phone_number_id=phone.id,
            to_wa_id="5511999999999",
            reply_to_message_id="wamid.reply",
            payload={
                "type": "reaction",
                "reaction": {"message_id": "wamid.target", "emoji": "😀"},
            },
            graph_base_url="https://graph.example",
        )
