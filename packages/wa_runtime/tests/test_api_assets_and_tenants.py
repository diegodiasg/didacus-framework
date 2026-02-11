from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from wa_runtime.db.base import Base
from wa_runtime.db.models import MetaCredential, PhoneNumber, Template, Tenant, TenantUser, Waba

from apps.api.main import app as fastapi_app
from apps.api.routes import deps as api_deps


@pytest.fixture()
def client_and_sessionlocal_assets():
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


def _seed_assets(SessionLocal, *, role: str) -> dict[str, str]:
    tenant_id = uuid.uuid4()
    actor_id = uuid.uuid4()
    api_key = "dev-api-key"

    waba = Waba(id=uuid.uuid4(), tenant_id=tenant_id, meta_waba_id="waba_123")
    phone1 = PhoneNumber(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        waba_id=waba.id,
        meta_phone_number_id="pn_1",
        display_phone_number="+5511999999999",
    )
    phone2 = PhoneNumber(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        waba_id=waba.id,
        meta_phone_number_id="pn_2",
        display_phone_number="+5511888888888",
    )

    with SessionLocal() as session:
        tenant = Tenant(
            id=tenant_id,
            name="Tenant",
            api_key_hash=api_deps.hash_api_key(str(tenant_id), api_key),
        )
        actor = TenantUser(
            id=actor_id,
            tenant_id=tenant_id,
            email="viewer@example.com",
            role=role,
            status="active",
        )
        cred = MetaCredential(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            waba_id=waba.id,
            access_token_ciphertext="token",
            encryption_key_id=None,
            is_active=True,
            token_status="valid",
            token_expires_at=datetime.now(UTC),
            last_validated_at=datetime.now(UTC),
        )
        t1 = Template(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            name="t1",
            language="en_US",
            status="approved",
            category="marketing",
            meta_template_id="meta_t1",
            components_json=[],
            payload_json={},
        )
        t2 = Template(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            name="t2",
            language="en_US",
            status="pending",
            category="marketing",
            meta_template_id=None,
            components_json=[],
            payload_json={},
        )
        session.add_all([tenant, actor, waba, phone1, phone2, cred, t1, t2])
        session.commit()

    return {
        "tenant_id": str(tenant_id),
        "actor_id": str(actor_id),
        "api_key": api_key,
        "meta_waba_id": "waba_123",
    }


def test_assets_status_endpoint_returns_counts_and_token_fields(
    client_and_sessionlocal_assets,
) -> None:
    client, SessionLocal = client_and_sessionlocal_assets
    ids = _seed_assets(SessionLocal, role="viewer")

    resp = client.get(
        "/v1/assets/status",
        params={"tenant_id": ids["tenant_id"], "meta_waba_id": ids["meta_waba_id"]},
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["phone_numbers_total"] == 2
    assert data["templates"]["total"] == 2
    assert data["templates"]["synced"] == 1
    assert data["token"]["status"] == "valid"


def test_rotate_api_key_invalidates_previous_key(client_and_sessionlocal_assets) -> None:
    client, SessionLocal = client_and_sessionlocal_assets
    ids = _seed_assets(SessionLocal, role="admin")

    rotate = client.post(
        f"/v1/tenants/{ids['tenant_id']}/rotate_api_key",
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
    )
    assert rotate.status_code == 200, rotate.text
    new_key = rotate.json()["api_key"]
    assert new_key and new_key != ids["api_key"]

    # Old key should no longer authorize.
    old_resp = client.get(
        "/v1/assets/status",
        params={"tenant_id": ids["tenant_id"], "meta_waba_id": ids["meta_waba_id"]},
        headers={"X-API-Key": ids["api_key"], "X-Actor-Id": ids["actor_id"]},
    )
    assert old_resp.status_code == 401

    # New key should authorize.
    new_resp = client.get(
        "/v1/assets/status",
        params={"tenant_id": ids["tenant_id"], "meta_waba_id": ids["meta_waba_id"]},
        headers={"X-API-Key": new_key, "X-Actor-Id": ids["actor_id"]},
    )
    assert new_resp.status_code == 200, new_resp.text
