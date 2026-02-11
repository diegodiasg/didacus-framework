from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from wa_runtime.db.base import Base
from wa_runtime.db.models import (
    Contact,
    Conversation,
    Message,
    MessageDirection,
    PhoneNumber,
    Tenant,
    TenantUser,
    Waba,
)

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


def _seed_tenant(
    SessionLocal, *, role: str = "admin", api_key: str = "dev-api-key"
) -> dict[str, str]:
    tenant_id = uuid.uuid4()
    actor_id = uuid.uuid4()
    with SessionLocal() as session:
        tenant = Tenant(
            id=tenant_id,
            name="Tenant",
            api_key_hash=api_deps.hash_api_key(str(tenant_id), api_key),
        )
        actor = TenantUser(
            id=actor_id,
            tenant_id=tenant_id,
            email=f"{role}@example.com",
            role=role,
            status="active",
        )
        session.add_all([tenant, actor])
        session.commit()
    return {"tenant_id": str(tenant_id), "actor_id": str(actor_id), "api_key": api_key}


def test_waba_bind_and_list(client_and_sessionlocal) -> None:
    client, SessionLocal = client_and_sessionlocal
    ids = _seed_tenant(SessionLocal, role="admin")

    bind = client.post(
        "/v1/wabas/bind",
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
        json={
            "tenant_id": ids["tenant_id"],
            "meta_waba_id": "waba_1",
            "meta_phone_number_id": "pn_1",
            "display_phone_number": "+5511999999999",
        },
    )
    assert bind.status_code == 200, bind.text
    payload = bind.json()
    assert payload["meta_waba_id"] == "waba_1"
    assert payload["meta_phone_number_id"] == "pn_1"
    assert payload["token_stored"] is False

    listed = client.get(
        "/v1/wabas",
        params={"tenant_id": ids["tenant_id"]},
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
    )
    assert listed.status_code == 200, listed.text
    items = listed.json()
    assert len(items) == 1
    assert items[0]["meta_waba_id"] == "waba_1"
    assert len(items[0]["phone_numbers"]) == 1


def test_waba_bind_rejects_cross_tenant_meta_waba(client_and_sessionlocal) -> None:
    client, SessionLocal = client_and_sessionlocal
    first = _seed_tenant(SessionLocal, role="admin", api_key="k1")
    second = _seed_tenant(SessionLocal, role="admin", api_key="k2")

    with SessionLocal() as session:
        waba = Waba(
            id=uuid.uuid4(),
            tenant_id=uuid.UUID(second["tenant_id"]),
            meta_waba_id="waba_conflict",
        )
        phone = PhoneNumber(
            id=uuid.uuid4(),
            tenant_id=uuid.UUID(second["tenant_id"]),
            waba_id=waba.id,
            meta_phone_number_id="pn_conflict",
            display_phone_number="+5511888888888",
        )
        session.add_all([waba, phone])
        session.commit()

    response = client.post(
        "/v1/wabas/bind",
        headers={"X-API-Key": first["api_key"], "X-Actor-Id": first["actor_id"]},
        json={
            "tenant_id": first["tenant_id"],
            "meta_waba_id": "waba_conflict",
            "meta_phone_number_id": "pn_new",
        },
    )
    assert response.status_code == 403


def test_agents_available_and_config_set_get(client_and_sessionlocal) -> None:
    client, SessionLocal = client_and_sessionlocal
    ids = _seed_tenant(SessionLocal, role="admin")

    with SessionLocal() as session:
        waba = Waba(id=uuid.uuid4(), tenant_id=uuid.UUID(ids["tenant_id"]), meta_waba_id="waba_1")
        phone = PhoneNumber(
            id=uuid.uuid4(),
            tenant_id=uuid.UUID(ids["tenant_id"]),
            waba_id=waba.id,
            meta_phone_number_id="pn_1",
            display_phone_number="+5511999999999",
        )
        session.add_all([waba, phone])
        session.commit()
        phone_id = str(phone.id)

    available = client.get(
        "/v1/agents/available",
        params={"tenant_id": ids["tenant_id"]},
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
    )
    assert available.status_code == 200, available.text
    names = {item["name"] for item in available.json()["items"]}
    assert "echo" in names
    assert "openai_stub" in names

    tenant_policy = client.put(
        "/v1/agents/config",
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
        json={
            "tenant_id": ids["tenant_id"],
            "scope": "tenant",
            "agent_name": "echo",
            "enabled": True,
        },
    )
    assert tenant_policy.status_code == 200, tenant_policy.text

    phone_policy = client.put(
        "/v1/agents/config",
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
        json={
            "tenant_id": ids["tenant_id"],
            "scope": "phone",
            "phone_number_id": phone_id,
            "agent_name": "openai_stub",
            "enabled": False,
        },
    )
    assert phone_policy.status_code == 200, phone_policy.text
    assert phone_policy.json()["policy"]["enabled"] is False

    config = client.get(
        "/v1/agents/config",
        params={"tenant_id": ids["tenant_id"], "phone_number_id": phone_id},
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
    )
    assert config.status_code == 200, config.text
    payload = config.json()
    assert payload["explicit"]["tenant"]["agent_name"] == "echo"
    assert payload["explicit"]["phone"]["agent_name"] == "openai_stub"
    assert payload["effective"]["enabled"] is False


def test_message_events_endpoint_masks_and_filters(client_and_sessionlocal) -> None:
    client, SessionLocal = client_and_sessionlocal
    ids = _seed_tenant(SessionLocal, role="viewer")
    tenant_uuid = uuid.UUID(ids["tenant_id"])

    with SessionLocal() as session:
        waba = Waba(id=uuid.uuid4(), tenant_id=tenant_uuid, meta_waba_id="waba_1")
        phone = PhoneNumber(
            id=uuid.uuid4(),
            tenant_id=tenant_uuid,
            waba_id=waba.id,
            meta_phone_number_id="pn_1",
            display_phone_number="+5511999999999",
        )
        contact = Contact(
            id=uuid.uuid4(),
            tenant_id=tenant_uuid,
            phone_number_id=phone.id,
            wa_id="551196664444",
        )
        conversation = Conversation(
            id=uuid.uuid4(),
            tenant_id=tenant_uuid,
            contact_id=contact.id,
            phone_number_id=phone.id,
        )
        message1 = Message(
            id=uuid.uuid4(),
            tenant_id=tenant_uuid,
            conversation_id=conversation.id,
            direction=MessageDirection.INBOUND,
            meta_message_id="wamid.1",
            type="text",
            payload_json={"type": "text", "text": {"body": "hello"}},
        )
        message2 = Message(
            id=uuid.uuid4(),
            tenant_id=tenant_uuid,
            conversation_id=conversation.id,
            direction=MessageDirection.OUTBOUND,
            meta_message_id="wamid.2",
            type="reaction",
            payload_json={"type": "reaction", "reaction": {"emoji": "😀"}},
        )
        session.add_all([waba, phone, contact, conversation, message1, message2])
        session.commit()

        phone_id = str(phone.id)

    resp = client.get(
        "/v1/messages/events",
        params={"tenant_id": ids["tenant_id"], "phone_number_id": phone_id},
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
    )
    assert resp.status_code == 200, resp.text
    payload = resp.json()
    assert payload["count"] == 2
    first = payload["items"][0]
    assert first["contact"]["wa_id_hash"]
    assert first["contact"]["wa_id_last4"] == "4444"
    assert "payload" not in first

    filtered = client.get(
        "/v1/messages/events",
        params={
            "tenant_id": ids["tenant_id"],
            "phone_number_id": phone_id,
            "type": "reaction",
            "include_payload": "true",
        },
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
    )
    assert filtered.status_code == 200, filtered.text
    filtered_payload = filtered.json()
    assert filtered_payload["count"] == 1
    assert filtered_payload["items"][0]["type"] == "reaction"
    assert filtered_payload["items"][0]["payload"]["reaction"]["emoji"] == "😀"
