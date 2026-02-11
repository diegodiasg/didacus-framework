from __future__ import annotations

import uuid

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from wa_runtime.db.base import Base
from wa_runtime.db.models import EmbeddedSignupSession, PhoneNumber, Tenant, Waba
from wa_runtime.services import embedded_signup


def test_embedded_signup_start_creates_session() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)

    with SessionLocal() as session:
        tenant = Tenant(id=uuid.uuid4(), name="Tenant")
        session.add(tenant)
        session.commit()

        result = embedded_signup.start_signup(
            session=session,
            tenant_id=tenant.id,
            app_id="app",
            redirect_uri="https://example.com/callback",
            base_url="https://example.com/oauth",
            config_id=None,
            scopes=["scope1"],
        )

        record = session.query(EmbeddedSignupSession).first()
        assert record is not None
        assert record.state_token == result["state"]


def test_embedded_signup_complete_upserts_assets() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)

    with SessionLocal() as session:
        tenant = Tenant(id=uuid.uuid4(), name="Tenant")
        session.add(tenant)
        session.commit()

        result = embedded_signup.start_signup(
            session=session,
            tenant_id=tenant.id,
            app_id="app",
            redirect_uri="https://example.com/callback",
            base_url="https://example.com/oauth",
            config_id=None,
            scopes=None,
        )

        payload = {
            "waba_id": "waba_123",
            "phone_numbers": [{"id": "phone_1", "display_phone_number": "+100"}],
        }
        embedded_signup.complete_signup(
            session=session,
            tenant_id=tenant.id,
            state_token=result["state"],
            payload=payload,
        )

        waba = session.query(Waba).first()
        phone = session.query(PhoneNumber).first()
        assert waba is not None
        assert phone is not None
