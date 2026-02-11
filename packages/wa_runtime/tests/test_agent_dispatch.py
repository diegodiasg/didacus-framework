from __future__ import annotations

import uuid

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from wa_runtime.db.base import Base
from wa_runtime.db.models import Contact, Conversation, PhoneNumber, Tenant, Waba
from wa_runtime.repos import agent_policies as agent_policy_repo
from wa_runtime.services import agent_dispatch


def test_echo_agent_dispatch(monkeypatch) -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)

    monkeypatch.setenv("DEFAULT_AGENT", "echo")

    calls = []

    def fake_send_text(*args, **kwargs):
        calls.append(kwargs)
        return {"messages": [{"id": "m1"}]}

    monkeypatch.setattr(agent_dispatch.message_send, "send_text", fake_send_text)

    with SessionLocal() as session:
        tenant = Tenant(id=uuid.uuid4(), name="Tenant")
        waba = Waba(id=uuid.uuid4(), tenant_id=tenant.id, meta_waba_id="waba")
        phone = PhoneNumber(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            waba_id=waba.id,
            meta_phone_number_id="phone",
        )
        contact = Contact(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            phone_number_id=phone.id,
            wa_id="55119999",
        )
        conversation = Conversation(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            contact_id=contact.id,
            phone_number_id=phone.id,
        )
        session.add_all([tenant, waba, phone, contact, conversation])
        session.commit()

        agent_dispatch.dispatch_agent_if_enabled(
            session=session,
            conversation=conversation,
            contact=contact,
            inbound_message={"text": {"body": "hello"}},
        )

    assert calls


def test_agent_policy_phone_scope_precedence(monkeypatch) -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)

    monkeypatch.setenv("DEFAULT_AGENT", "openai_stub")
    calls = []

    def fake_send_text(*args, **kwargs):
        calls.append(kwargs)
        return {"messages": [{"id": "m2"}]}

    monkeypatch.setattr(agent_dispatch.message_send, "send_text", fake_send_text)

    with SessionLocal() as session:
        tenant = Tenant(id=uuid.uuid4(), name="Tenant")
        waba = Waba(id=uuid.uuid4(), tenant_id=tenant.id, meta_waba_id="waba")
        phone = PhoneNumber(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            waba_id=waba.id,
            meta_phone_number_id="phone",
        )
        contact = Contact(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            phone_number_id=phone.id,
            wa_id="55118888",
        )
        conversation = Conversation(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            contact_id=contact.id,
            phone_number_id=phone.id,
        )
        session.add_all([tenant, waba, phone, contact, conversation])
        session.flush()

        agent_policy_repo.upsert_policy(
            session,
            tenant_id=str(tenant.id),
            phone_number_id=None,
            agent_name="openai_stub",
            enabled=True,
            settings={},
        )
        agent_policy_repo.upsert_policy(
            session,
            tenant_id=str(tenant.id),
            phone_number_id=phone.id,
            agent_name="echo",
            enabled=True,
            settings={},
        )
        session.commit()

        agent_dispatch.dispatch_agent_if_enabled(
            session=session,
            conversation=conversation,
            contact=contact,
            inbound_message={"text": {"body": "hello phone"}},
        )

    assert calls
