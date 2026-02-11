from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import respx
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from wa_runtime.db.base import Base
from wa_runtime.db.models import Conversation
from wa_runtime.repos import meta_credentials as credential_repo
from wa_runtime.repos import phone_numbers as phone_repo
from wa_runtime.repos import wabas as waba_repo
from wa_runtime.repos import webhook_events as webhook_repo
from wa_runtime.services.webhook_process import process_webhook_event


@respx.mock
def test_process_webhook_marks_read_and_opens_window(monkeypatch) -> None:
    monkeypatch.setenv("META_GRAPH_BASE_URL", "https://graph.example")
    monkeypatch.setenv("AUTO_MARK_READ", "true")
    monkeypatch.setenv("MARK_READ_MAX_AGE_DAYS", "30")
    monkeypatch.delenv("DEFAULT_AGENT", raising=False)

    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)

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
                                        "id": "wamid.inbound1",
                                        "from": "5511999999999",
                                        "timestamp": str(ts),
                                        "type": "text",
                                        "text": {"body": "hi"},
                                    }
                                ],
                            },
                        }
                    ],
                }
            ],
        }

        event, inserted = webhook_repo.insert_webhook_event(
            session, idempotency_key="k1", payload=payload, tenant_id=tenant_id
        )
        assert inserted is True
        session.commit()

        route = respx.post("https://graph.example/718350048017290/messages").mock(
            return_value=httpx.Response(200, json={"success": True})
        )

        # Under test: should set conversation window and send mark-read.
        process_webhook_event(session, str(event.id))
        session.commit()

        assert route.called
        req = route.calls[0].request
        assert req.headers["Authorization"] == "Bearer token123"
        payload_sent = json.loads(req.content)
        assert payload_sent["status"] == "read"
        assert payload_sent["message_id"] == "wamid.inbound1"

        conversation = session.execute(select(Conversation)).scalar_one()
        assert conversation.last_inbound_at is not None
        assert conversation.window_expires_at is not None


@respx.mock
def test_process_webhook_skips_mark_read_when_too_old(monkeypatch) -> None:
    monkeypatch.setenv("META_GRAPH_BASE_URL", "https://graph.example")
    monkeypatch.setenv("AUTO_MARK_READ", "true")
    monkeypatch.setenv("MARK_READ_MAX_AGE_DAYS", "30")
    monkeypatch.delenv("DEFAULT_AGENT", raising=False)

    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)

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

        ts = int((datetime.now(UTC) - timedelta(days=31)).timestamp())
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
                                        "id": "wamid.inbound_old",
                                        "from": "5511999999999",
                                        "timestamp": str(ts),
                                        "type": "text",
                                        "text": {"body": "old"},
                                    }
                                ],
                            },
                        }
                    ],
                }
            ],
        }

        event, _ = webhook_repo.insert_webhook_event(
            session, idempotency_key="k2", payload=payload, tenant_id=tenant_id
        )
        session.commit()

        route = respx.post("https://graph.example/718350048017290/messages").mock(
            return_value=httpx.Response(200, json={"success": True})
        )

        process_webhook_event(session, str(event.id))
        session.commit()

        assert not route.called
