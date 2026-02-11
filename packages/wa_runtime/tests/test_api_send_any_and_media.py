from __future__ import annotations

import uuid
from datetime import UTC, datetime

import httpx
import pytest
import respx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from wa_runtime.db.base import Base
from wa_runtime.db.models import MediaObject, MetaCredential, PhoneNumber, Tenant, TenantUser, Waba
from wa_runtime.repos import contacts as contact_repo
from wa_runtime.repos import conversations as conversation_repo
from wa_runtime.services.conversation_window import apply_inbound_message

from apps.api.main import app as fastapi_app
from apps.api.routes import deps as api_deps


@pytest.fixture()
def client_and_sessionlocal():
    engine = create_engine(
        "sqlite+pysqlite://",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    fastapi_app.dependency_overrides[api_deps.get_db] = override_get_db
    client = TestClient(fastapi_app)
    try:
        yield client, SessionLocal
    finally:
        fastapi_app.dependency_overrides.clear()


def _seed_base_assets(SessionLocal, *, open_window: bool) -> dict[str, str]:
    tenant_id = uuid.uuid4()
    actor_id = uuid.uuid4()
    waba_id = uuid.uuid4()
    phone_id = uuid.uuid4()
    api_key = "dev-api-key"
    meta_phone_number_id = "pn_123"

    with SessionLocal() as session:
        tenant = Tenant(
            id=tenant_id,
            name="Tenant",
            api_key_hash=api_deps.hash_api_key(str(tenant_id), api_key),
        )
        user = TenantUser(
            id=actor_id,
            tenant_id=tenant_id,
            email="actor@example.com",
            status="active",
            role="operator",
        )
        waba = Waba(id=waba_id, tenant_id=tenant_id, meta_waba_id="waba_123")
        phone = PhoneNumber(
            id=phone_id,
            tenant_id=tenant_id,
            waba_id=waba_id,
            meta_phone_number_id=meta_phone_number_id,
        )
        cred = MetaCredential(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            waba_id=waba_id,
            access_token_ciphertext="token",
            is_active=True,
            token_status="unknown",
        )
        session.add_all([tenant, user, waba, phone, cred])
        session.commit()

        if open_window:
            contact = contact_repo.get_or_create_contact(
                session, tenant_id, phone_id, "5511999999999"
            )
            conversation = conversation_repo.get_or_create_conversation(
                session, tenant_id, contact.id, phone_id
            )
            apply_inbound_message(conversation, now=datetime.now(UTC))
            session.commit()

    return {
        "tenant_id": str(tenant_id),
        "actor_id": str(actor_id),
        "phone_id": str(phone_id),
        "api_key": api_key,
        "meta_phone_number_id": meta_phone_number_id,
    }


@respx.mock
def test_api_send_any_text_success(client_and_sessionlocal) -> None:
    client, SessionLocal = client_and_sessionlocal
    ids = _seed_base_assets(SessionLocal, open_window=True)

    respx.post(
        f"https://graph.facebook.com/v19.0/{ids['meta_phone_number_id']}/messages"
    ).mock(
        return_value=httpx.Response(
            200,
            json={"messaging_product": "whatsapp", "messages": [{"id": "wamid.1"}]},
        )
    )

    resp = client.post(
        "/v1/messages/send_any",
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
        json={
            "tenant_id": ids["tenant_id"],
            "phone_number_id": ids["phone_id"],
            "to_wa_id": "5511999999999",
            "type": "text",
            "text": {"body": "hi"},
        },
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["messages"][0]["id"] == "wamid.1"


@respx.mock
def test_api_send_any_audio_success(client_and_sessionlocal) -> None:
    client, SessionLocal = client_and_sessionlocal
    ids = _seed_base_assets(SessionLocal, open_window=True)

    route = respx.post(
        f"https://graph.facebook.com/v19.0/{ids['meta_phone_number_id']}/messages"
    ).mock(
        return_value=httpx.Response(
            200,
            json={"messaging_product": "whatsapp", "messages": [{"id": "wamid.1"}]},
        )
    )

    resp = client.post(
        "/v1/messages/send_any",
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
        json={
            "tenant_id": ids["tenant_id"],
            "phone_number_id": ids["phone_id"],
            "to_wa_id": "5511999999999",
            "type": "audio",
            "audio": {"id": "media123", "voice": False},
        },
    )
    assert resp.status_code == 200, resp.text
    assert route.called


@respx.mock
def test_api_send_any_contacts_success(client_and_sessionlocal) -> None:
    client, SessionLocal = client_and_sessionlocal
    ids = _seed_base_assets(SessionLocal, open_window=True)

    route = respx.post(
        f"https://graph.facebook.com/v19.0/{ids['meta_phone_number_id']}/messages"
    ).mock(
        return_value=httpx.Response(
            200,
            json={"messaging_product": "whatsapp", "messages": [{"id": "wamid.1"}]},
        )
    )

    resp = client.post(
        "/v1/messages/send_any",
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
        json={
            "tenant_id": ids["tenant_id"],
            "phone_number_id": ids["phone_id"],
            "to_wa_id": "5511999999999",
            "type": "contacts",
            "contacts": [
                {
                    "name": {"formatted_name": "Barbara", "first_name": "Barbara"},
                    "phones": [{"phone": "+5511"}],
                }
            ],
        },
    )
    assert resp.status_code == 200, resp.text
    assert route.called


def test_api_send_any_contacts_rejects_missing_name_fields(client_and_sessionlocal) -> None:
    client, SessionLocal = client_and_sessionlocal
    ids = _seed_base_assets(SessionLocal, open_window=True)

    resp = client.post(
        "/v1/messages/send_any",
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
        json={
            "tenant_id": ids["tenant_id"],
            "phone_number_id": ids["phone_id"],
            "to_wa_id": "5511999999999",
            "type": "contacts",
            "contacts": [{"name": {"formatted_name": "Barbara"}}],
        },
    )
    assert resp.status_code == 422, resp.text


@respx.mock
def test_api_send_any_reaction_success(client_and_sessionlocal) -> None:
    client, SessionLocal = client_and_sessionlocal
    ids = _seed_base_assets(SessionLocal, open_window=True)

    route = respx.post(
        f"https://graph.facebook.com/v19.0/{ids['meta_phone_number_id']}/messages"
    ).mock(
        return_value=httpx.Response(
            200,
            json={"messaging_product": "whatsapp", "messages": [{"id": "wamid.1"}]},
        )
    )

    resp = client.post(
        "/v1/messages/send_any",
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
        json={
            "tenant_id": ids["tenant_id"],
            "phone_number_id": ids["phone_id"],
            "to_wa_id": "5511999999999",
            "type": "reaction",
            "reaction": {"message_id": "wamid.target", "emoji": "😀"},
        },
    )
    assert resp.status_code == 200, resp.text
    assert route.called


def test_api_send_any_reaction_rejects_reply_to_message_id(client_and_sessionlocal) -> None:
    client, SessionLocal = client_and_sessionlocal
    ids = _seed_base_assets(SessionLocal, open_window=True)

    resp = client.post(
        "/v1/messages/send_any",
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
        json={
            "tenant_id": ids["tenant_id"],
            "phone_number_id": ids["phone_id"],
            "to_wa_id": "5511999999999",
            "type": "reaction",
            "reply_to_message_id": "wamid.reply",
            "reaction": {"message_id": "wamid.target", "emoji": "😀"},
        },
    )
    assert resp.status_code == 422, resp.text


def test_api_send_any_contacts_rejects_empty_list(client_and_sessionlocal) -> None:
    client, SessionLocal = client_and_sessionlocal
    ids = _seed_base_assets(SessionLocal, open_window=True)

    resp = client.post(
        "/v1/messages/send_any",
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
        json={
            "tenant_id": ids["tenant_id"],
            "phone_number_id": ids["phone_id"],
            "to_wa_id": "5511999999999",
            "type": "contacts",
            "contacts": [],
        },
    )
    assert resp.status_code == 422, resp.text


def test_api_send_any_audio_rejects_missing_id_or_link(client_and_sessionlocal) -> None:
    client, SessionLocal = client_and_sessionlocal
    ids = _seed_base_assets(SessionLocal, open_window=True)

    resp = client.post(
        "/v1/messages/send_any",
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
        json={
            "tenant_id": ids["tenant_id"],
            "phone_number_id": ids["phone_id"],
            "to_wa_id": "5511999999999",
            "type": "audio",
            "audio": {},
        },
    )
    assert resp.status_code == 422, resp.text


@respx.mock
def test_api_send_any_interactive_location_request_passthrough(client_and_sessionlocal) -> None:
    client, SessionLocal = client_and_sessionlocal
    ids = _seed_base_assets(SessionLocal, open_window=True)

    route = respx.post(
        f"https://graph.facebook.com/v19.0/{ids['meta_phone_number_id']}/messages"
    ).mock(
        return_value=httpx.Response(
            200,
            json={"messaging_product": "whatsapp", "messages": [{"id": "wamid.1"}]},
        )
    )

    interactive = {
        "type": "location_request_message",
        "body": {"text": "Send location"},
        "action": {"name": "send_location"},
    }

    resp = client.post(
        "/v1/messages/send_any",
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
        json={
            "tenant_id": ids["tenant_id"],
            "phone_number_id": ids["phone_id"],
            "to_wa_id": "5511999999999",
            "type": "interactive",
            "interactive": interactive,
        },
    )
    assert resp.status_code == 200, resp.text
    assert route.called


def test_api_send_any_blocks_when_window_closed(client_and_sessionlocal) -> None:
    client, SessionLocal = client_and_sessionlocal
    ids = _seed_base_assets(SessionLocal, open_window=False)

    resp = client.post(
        "/v1/messages/send_any",
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
        json={
            "tenant_id": ids["tenant_id"],
            "phone_number_id": ids["phone_id"],
            "to_wa_id": "5511999999999",
            "type": "text",
            "text": {"body": "hi"},
        },
    )
    assert resp.status_code == 409


@respx.mock
def test_api_media_upload_success_persists(client_and_sessionlocal) -> None:
    client, SessionLocal = client_and_sessionlocal
    ids = _seed_base_assets(SessionLocal, open_window=False)

    respx.post(
        f"https://graph.facebook.com/v19.0/{ids['meta_phone_number_id']}/media"
    ).mock(return_value=httpx.Response(200, json={"id": "media_1"}))

    resp = client.post(
        "/v1/media/upload",
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
        data={"tenant_id": ids["tenant_id"], "phone_number_id": ids["phone_id"]},
        files={"file": ("hello.txt", b"hello", "text/plain")},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["media_id"] == "media_1"
    assert data["mime_type"] == "text/plain"

    with SessionLocal() as session:
        record = session.query(MediaObject).filter_by(meta_media_id="media_1").one_or_none()
        assert record is not None
