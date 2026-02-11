from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from wa_runtime.db.base import Base
from wa_runtime.db.models import Message
from wa_runtime.repos import meta_credentials as credential_repo
from wa_runtime.repos import phone_numbers as phone_repo
from wa_runtime.repos import wabas as waba_repo
from wa_runtime.repos import webhook_events as webhook_repo
from wa_runtime.services.webhook_process import process_webhook_event


def _make_sessionlocal():
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)


def test_process_webhook_interactive_button_reply_sets_normalized_text(monkeypatch) -> None:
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
                                        "id": "wamid.button_reply1",
                                        "from": "5511999999999",
                                        "timestamp": str(ts),
                                        "type": "interactive",
                                        "interactive": {
                                            "type": "button_reply",
                                            "button_reply": {
                                                "id": "change-button",
                                                "title": "Change",
                                            },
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
            session,
            idempotency_key="k_button_reply",
            payload=payload,
            tenant_id=tenant_id,
        )
        assert inserted is True
        session.commit()

        process_webhook_event(session, str(event.id))
        session.commit()

        msg = session.execute(select(Message)).scalar_one()
        assert msg.type == "interactive"
        assert msg.payload_json.get("normalized_text") == "Change"


def test_process_webhook_interactive_list_reply_sets_normalized_text(monkeypatch) -> None:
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
                                        "id": "wamid.list_reply1",
                                        "from": "5511999999999",
                                        "timestamp": str(ts),
                                        "type": "interactive",
                                        "interactive": {
                                            "type": "list_reply",
                                            "list_reply": {
                                                "id": "priority_express",
                                                "title": "Priority Mail Express",
                                                "description": "Next Day to 2 Days",
                                            },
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
            session,
            idempotency_key="k_list_reply",
            payload=payload,
            tenant_id=tenant_id,
        )
        assert inserted is True
        session.commit()

        process_webhook_event(session, str(event.id))
        session.commit()

        msg = session.execute(select(Message)).scalar_one()
        assert msg.type == "interactive"
        assert msg.payload_json.get("normalized_text") == "Priority Mail Express"

