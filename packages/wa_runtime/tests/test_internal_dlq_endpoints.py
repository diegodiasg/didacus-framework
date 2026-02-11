from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from wa_runtime.db.base import Base
from wa_runtime.db.models import AuditLog, Tenant, WebhookEvent

from apps.api.main import app as fastapi_app
from apps.api.routes import deps as api_deps
from apps.api.routes import internal_dlq


@pytest.fixture()
def client_and_sessionlocal_internal():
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


def test_internal_dlq_requires_internal_token(
    client_and_sessionlocal_internal,
    monkeypatch,
) -> None:
    client, _ = client_and_sessionlocal_internal
    monkeypatch.setattr(internal_dlq.settings, "internal_api_token", "secret")

    resp = client.get("/internal/dlq")
    assert resp.status_code == 401

    resp2 = client.get("/internal/dlq", headers={"X-Internal-Token": "secret"})
    assert resp2.status_code == 200
    assert resp2.json() == []


def test_internal_dlq_replay_resets_state_and_enqueues(
    client_and_sessionlocal_internal,
    monkeypatch,
) -> None:
    client, SessionLocal = client_and_sessionlocal_internal
    monkeypatch.setattr(internal_dlq.settings, "internal_api_token", "secret")

    tenant_id = uuid.uuid4()
    event_id = uuid.uuid4()

    with SessionLocal() as session:
        session.add(Tenant(id=tenant_id, name="Tenant", api_key_hash=None))
        session.add(
            WebhookEvent(
                id=event_id,
                tenant_id=tenant_id,
                idempotency_key="k1",
                raw_payload={},
                received_at=datetime.now(UTC),
                processed_at=datetime.now(UTC),
                processing_error="DLQ: boom",
                dlq_at=datetime.now(UTC),
                retry_count=5,
            )
        )
        session.commit()

    calls: list[str] = []

    def _fake_delay(eid: str) -> None:
        calls.append(eid)

    monkeypatch.setattr(internal_dlq.process_webhook_event_dlq, "delay", _fake_delay)

    resp = client.post(
        f"/internal/dlq/{event_id}/replay",
        headers={"X-Internal-Token": "secret", "X-Internal-Actor-Id": "ops"},
    )
    assert resp.status_code == 200, resp.text
    assert calls == [str(event_id)]

    with SessionLocal() as session:
        event = session.get(WebhookEvent, event_id)
        assert event is not None
        assert event.processed_at is None
        assert event.processing_error is None
        assert event.dlq_at is None
        assert int(event.retry_count) == 6

        logs = session.query(AuditLog).filter(AuditLog.action == "dlq.replay").all()
        assert len(logs) == 1
