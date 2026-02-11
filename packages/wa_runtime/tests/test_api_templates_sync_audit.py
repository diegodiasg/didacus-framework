from __future__ import annotations

import uuid

import httpx
import pytest
import respx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from wa_runtime.db.base import Base
from wa_runtime.db.models import AuditLog, MetaCredential, Template, Tenant, TenantUser, Waba

from apps.api.main import app as fastapi_app
from apps.api.routes import deps as api_deps


@pytest.fixture()
def client_and_sessionlocal_templates():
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


@respx.mock
def test_templates_sync_records_audit_log(client_and_sessionlocal_templates) -> None:
    client, SessionLocal = client_and_sessionlocal_templates
    tenant_id = uuid.uuid4()
    actor_id = uuid.uuid4()
    api_key = "dev-api-key"
    meta_waba_id = "waba_123"

    with SessionLocal() as session:
        session.add(
            Tenant(
                id=tenant_id,
                name="Tenant",
                api_key_hash=api_deps.hash_api_key(str(tenant_id), api_key),
            )
        )
        session.add(
            TenantUser(
                id=actor_id,
                tenant_id=tenant_id,
                email="operator@example.com",
                role="operator",
                status="active",
            )
        )
        waba = Waba(id=uuid.uuid4(), tenant_id=tenant_id, meta_waba_id=meta_waba_id)
        session.add(waba)
        session.add(
            MetaCredential(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                waba_id=waba.id,
                access_token_ciphertext="token",
                encryption_key_id=None,
                is_active=True,
                token_status="unknown",
            )
        )
        session.commit()

    respx.get(f"https://graph.facebook.com/v19.0/{meta_waba_id}/message_templates").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    {
                        "id": "t1",
                        "name": "hello_world",
                        "language": "en_US",
                        "status": "APPROVED",
                        "category": "MARKETING",
                        "components": [],
                    }
                ]
            },
        )
    )

    resp = client.get(
        "/v1/templates/sync",
        params={"tenant_id": str(tenant_id), "meta_waba_id": meta_waba_id},
        headers={"X-API-Key": api_key, "X-Actor-Id": str(actor_id)},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["synced"] == 1

    with SessionLocal() as session:
        audits = session.query(AuditLog).filter(AuditLog.action == "template.sync").all()
        assert len(audits) == 1
        templates = session.query(Template).filter(Template.tenant_id == tenant_id).all()
        assert len(templates) == 1
