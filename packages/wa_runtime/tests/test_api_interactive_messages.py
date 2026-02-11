from __future__ import annotations

import json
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
from wa_runtime.db.models import MetaCredential, PhoneNumber, Tenant, TenantUser, Waba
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
def test_api_send_any_interactive_cta_url_success(client_and_sessionlocal) -> None:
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
        "type": "cta_url",
        "header": {"type": "text", "text": "New dates"},
        "body": {"text": "Tap the button below to see available dates."},
        "action": {
            "name": "cta_url",
            "parameters": {"display_text": "See Dates", "url": "https://example.com"},
        },
        "footer": {"text": "Dates subject to change."},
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
    sent = json.loads(route.calls[0].request.content)
    assert sent["interactive"]["type"] == "cta_url"


@respx.mock
def test_api_send_any_interactive_list_success(client_and_sessionlocal) -> None:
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
        "type": "list",
        "header": {"type": "text", "text": "Choose Shipping Option"},
        "body": {"text": "Which shipping option do you prefer?"},
        "footer": {"text": "Lucky Shrub"},
        "action": {
            "button": "Shipping Options",
            "sections": [
                {
                    "title": "I want it ASAP!",
                    "rows": [
                        {
                            "id": "priority_express",
                            "title": "Priority Mail Express",
                            "description": "Next Day to 2 Days",
                        },
                        {
                            "id": "priority_mail",
                            "title": "Priority Mail",
                            "description": "1-3 Days",
                        },
                    ],
                },
                {
                    "title": "I can wait a bit",
                    "rows": [
                        {
                            "id": "ground",
                            "title": "Ground",
                            "description": "2-5 Days",
                        },
                        {
                            "id": "slow",
                            "title": "Slow",
                            "description": "2-8 Days",
                        },
                    ],
                },
            ],
        },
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


@respx.mock
def test_api_send_any_interactive_reply_buttons_success(client_and_sessionlocal) -> None:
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
        "type": "button",
        "body": {"text": "Use the buttons below if you need to reschedule."},
        "action": {
            "buttons": [
                {"type": "reply", "reply": {"id": "change-button", "title": "Change"}},
                {"type": "reply", "reply": {"id": "cancel-button", "title": "Cancel"}},
            ]
        },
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


@respx.mock
def test_api_send_any_interactive_location_request_success(client_and_sessionlocal) -> None:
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
        "body": {"text": "Please send your location"},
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


@respx.mock
def test_api_send_any_interactive_carousel_product_success(client_and_sessionlocal) -> None:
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
        "type": "carousel",
        "body": {"text": "Check out our featured products!"},
        "action": {
            "cards": [
                {
                    "card_index": 0,
                    "type": "product",
                    "action": {
                        "product_retailer_id": "abc123xyz",
                        "catalog_id": "123456789",
                    },
                },
                {
                    "card_index": 1,
                    "type": "product",
                    "action": {
                        "product_retailer_id": "def456uvw",
                        "catalog_id": "123456789",
                    },
                },
            ]
        },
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


def test_api_send_any_interactive_list_rejects_too_many_rows(client_and_sessionlocal) -> None:
    client, SessionLocal = client_and_sessionlocal
    ids = _seed_base_assets(SessionLocal, open_window=True)

    rows = [{"id": f"r{i}", "title": f"Row{i}"} for i in range(11)]
    interactive = {
        "type": "list",
        "body": {"text": "Which option?"},
        "action": {"button": "Options", "sections": [{"title": "S", "rows": rows}]},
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
    assert resp.status_code == 422, resp.text


def test_api_send_any_interactive_button_rejects_four_buttons(client_and_sessionlocal) -> None:
    client, SessionLocal = client_and_sessionlocal
    ids = _seed_base_assets(SessionLocal, open_window=True)

    interactive = {
        "type": "button",
        "body": {"text": "Pick one"},
        "action": {
            "buttons": [
                {"type": "reply", "reply": {"id": "b1", "title": "B1"}},
                {"type": "reply", "reply": {"id": "b2", "title": "B2"}},
                {"type": "reply", "reply": {"id": "b3", "title": "B3"}},
                {"type": "reply", "reply": {"id": "b4", "title": "B4"}},
            ]
        },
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
    assert resp.status_code == 422, resp.text


def test_api_send_any_interactive_cta_url_rejects_missing_url(client_and_sessionlocal) -> None:
    client, SessionLocal = client_and_sessionlocal
    ids = _seed_base_assets(SessionLocal, open_window=True)

    interactive = {
        "type": "cta_url",
        "body": {"text": "Tap"},
        "action": {"name": "cta_url", "parameters": {"display_text": "See"}},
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
    assert resp.status_code == 422, resp.text


def test_api_send_any_interactive_carousel_rejects_duplicate_index(client_and_sessionlocal) -> None:
    client, SessionLocal = client_and_sessionlocal
    ids = _seed_base_assets(SessionLocal, open_window=True)

    interactive = {
        "type": "carousel",
        "body": {"text": "Products"},
        "action": {
            "cards": [
                {
                    "card_index": 0,
                    "type": "product",
                    "action": {"product_retailer_id": "a", "catalog_id": "c"},
                },
                {
                    "card_index": 0,
                    "type": "product",
                    "action": {"product_retailer_id": "b", "catalog_id": "c"},
                },
            ]
        },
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
    assert resp.status_code == 422, resp.text


@respx.mock
def test_api_mark_read_typing_indicator_sends_payload(client_and_sessionlocal) -> None:
    client, SessionLocal = client_and_sessionlocal
    ids = _seed_base_assets(SessionLocal, open_window=False)

    route = respx.post(
        f"https://graph.facebook.com/v19.0/{ids['meta_phone_number_id']}/messages"
    ).mock(return_value=httpx.Response(200, json={"success": True}))

    resp = client.post(
        "/v1/messages/mark_read",
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
        json={
            "tenant_id": ids["tenant_id"],
            "phone_number_id": ids["phone_id"],
            "message_id": "wamid.abc",
            "typing_indicator_type": "text",
        },
    )
    assert resp.status_code == 200, resp.text
    assert route.called

    sent = json.loads(route.calls[0].request.content)
    assert sent["status"] == "read"
    assert sent["message_id"] == "wamid.abc"
    assert sent["typing_indicator"] == {"type": "text"}
