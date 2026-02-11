from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime

import httpx
import respx
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from wa_runtime.db.base import Base
from wa_runtime.db.models import Conversation, Message
from wa_runtime.repos import meta_credentials as credential_repo
from wa_runtime.repos import phone_numbers as phone_repo
from wa_runtime.repos import wabas as waba_repo
from wa_runtime.repos import webhook_events as webhook_repo
from wa_runtime.services.webhook_process import process_webhook_event


def _make_sessionlocal():
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)


@respx.mock
def test_process_webhook_inbound_audio_normalizes_and_marks_read(monkeypatch) -> None:
    monkeypatch.setenv("META_GRAPH_BASE_URL", "https://graph.example")
    monkeypatch.setenv("AUTO_MARK_READ", "true")
    monkeypatch.setenv("MARK_READ_MAX_AGE_DAYS", "30")
    monkeypatch.delenv("DEFAULT_AGENT", raising=False)

    SessionLocal = _make_sessionlocal()
    tenant_id = uuid.uuid4()

    with SessionLocal() as session:
        waba = waba_repo.get_or_create_waba(session, tenant_id, "1234795488275742")
        phone = phone_repo.get_or_create_phone_number(
            session,
            tenant_id=tenant_id,
            waba_id=waba.id,
            meta_phone_number_id="718350048017290",
            display_phone_number="5511988087588",
        )
        credential_repo.upsert_token(session, tenant_id, "token123", waba_id=waba.id)

        ts = int(datetime.now(UTC).timestamp())
        payload = {
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "id": "1234795488275742",
                    "changes": [
                        {
                            "field": "messages",
                            "value": {
                                "messaging_product": "whatsapp",
                                "metadata": {"phone_number_id": "718350048017290"},
                                "messages": [
                                    {
                                        "id": "wamid.audio1",
                                        "from": "5511999999999",
                                        "timestamp": str(ts),
                                        "type": "audio",
                                        "audio": {"id": "media_1", "voice": True},
                                    }
                                ],
                            },
                        }
                    ],
                }
            ],
        }

        event, inserted = webhook_repo.insert_webhook_event(
            session, idempotency_key="k_audio", payload=payload, tenant_id=tenant_id
        )
        assert inserted is True
        session.commit()

        route = respx.post("https://graph.example/718350048017290/messages").mock(
            return_value=httpx.Response(200, json={"success": True})
        )

        process_webhook_event(session, str(event.id))
        session.commit()

        assert route.called
        payload_sent = json.loads(route.calls[0].request.content)
        assert payload_sent["status"] == "read"
        assert payload_sent["message_id"] == "wamid.audio1"

        conversation = session.execute(select(Conversation)).scalar_one()
        assert conversation.last_inbound_at is not None
        assert conversation.window_expires_at is not None

        msg = session.execute(select(Message)).scalar_one()
        assert msg.type == "audio"
        assert msg.payload_json.get("normalized_text") == "voice"
        assert msg.payload_json.get("audio", {}).get("id") == "media_1"
        assert msg.payload_json.get("from") == "5511999999999"
        assert msg.payload_json.get("id") == "wamid.audio1"

        assert phone.id == conversation.phone_number_id


def test_process_webhook_inbound_contacts_normalizes(monkeypatch) -> None:
    monkeypatch.setenv("AUTO_MARK_READ", "false")
    monkeypatch.delenv("DEFAULT_AGENT", raising=False)

    SessionLocal = _make_sessionlocal()
    tenant_id = uuid.uuid4()

    with SessionLocal() as session:
        waba = waba_repo.get_or_create_waba(session, tenant_id, "1234795488275742")
        phone_repo.get_or_create_phone_number(
            session,
            tenant_id=tenant_id,
            waba_id=waba.id,
            meta_phone_number_id="718350048017290",
            display_phone_number="5511988087588",
        )
        credential_repo.upsert_token(session, tenant_id, "token123", waba_id=waba.id)

        ts = int(datetime.now(UTC).timestamp())
        payload = {
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "id": "1234795488275742",
                    "changes": [
                        {
                            "field": "messages",
                            "value": {
                                "messaging_product": "whatsapp",
                                "metadata": {"phone_number_id": "718350048017290"},
                                "messages": [
                                    {
                                        "id": "wamid.contacts1",
                                        "from": "5511999999999",
                                        "timestamp": str(ts),
                                        "type": "contacts",
                                        "contacts": [{"name": {"formatted_name": "Barbara"}}],
                                    }
                                ],
                            },
                        }
                    ],
                }
            ],
        }

        event, inserted = webhook_repo.insert_webhook_event(
            session, idempotency_key="k_contacts", payload=payload, tenant_id=tenant_id
        )
        assert inserted is True
        session.commit()

        process_webhook_event(session, str(event.id))
        session.commit()

        msg = session.execute(select(Message)).scalar_one()
        assert msg.type == "contacts"
        assert msg.payload_json.get("normalized_text") == "contact_card"


def test_process_webhook_inbound_reaction_normalizes(monkeypatch) -> None:
    monkeypatch.setenv("AUTO_MARK_READ", "false")
    monkeypatch.delenv("DEFAULT_AGENT", raising=False)

    SessionLocal = _make_sessionlocal()
    tenant_id = uuid.uuid4()

    with SessionLocal() as session:
        waba = waba_repo.get_or_create_waba(session, tenant_id, "1234795488275742")
        phone_repo.get_or_create_phone_number(
            session,
            tenant_id=tenant_id,
            waba_id=waba.id,
            meta_phone_number_id="718350048017290",
            display_phone_number="5511988087588",
        )
        credential_repo.upsert_token(session, tenant_id, "token123", waba_id=waba.id)

        ts = int(datetime.now(UTC).timestamp())
        payload = {
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "id": "1234795488275742",
                    "changes": [
                        {
                            "field": "messages",
                            "value": {
                                "messaging_product": "whatsapp",
                                "metadata": {"phone_number_id": "718350048017290"},
                                "messages": [
                                    {
                                        "id": "wamid.reaction1",
                                        "from": "5511999999999",
                                        "timestamp": str(ts),
                                        "type": "reaction",
                                        "reaction": {
                                            "message_id": "wamid.target",
                                            "emoji": "😀",
                                        },
                                    }
                                ],
                            },
                        }
                    ],
                }
            ],
        }

        event, inserted = webhook_repo.insert_webhook_event(
            session, idempotency_key="k_reaction", payload=payload, tenant_id=tenant_id
        )
        assert inserted is True
        session.commit()

        process_webhook_event(session, str(event.id))
        session.commit()

        msg = session.execute(select(Message)).scalar_one()
        assert msg.type == "reaction"
        assert msg.payload_json.get("normalized_text") == "reaction:😀"

