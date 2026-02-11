from __future__ import annotations

import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from wa_runtime.db.base import Base
from wa_runtime.db.models import Tenant, TenantUser
from wa_runtime.services import tenant_guard


def test_require_role_allows_matching_role() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)

    tenant_id = uuid.uuid4()
    user_id = uuid.uuid4()

    with SessionLocal() as session:
        session.add(Tenant(id=tenant_id, name="Tenant"))
        session.add(
            TenantUser(id=user_id, tenant_id=tenant_id, email="user@example.com", role="operator")
        )
        session.commit()

        tenant_guard.require_role(session, str(tenant_id), str(user_id), ("operator", "admin"))


def test_require_role_rejects_missing_user() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)

    tenant_id = uuid.uuid4()
    user_id = uuid.uuid4()

    with SessionLocal() as session:
        session.add(Tenant(id=tenant_id, name="Tenant"))
        session.commit()

        with pytest.raises(tenant_guard.TenantGuardError):
            tenant_guard.require_role(session, str(tenant_id), str(user_id), ("admin",))


def test_require_role_rejects_insufficient_role() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)

    tenant_id = uuid.uuid4()
    user_id = uuid.uuid4()

    with SessionLocal() as session:
        session.add(Tenant(id=tenant_id, name="Tenant"))
        session.add(
            TenantUser(id=user_id, tenant_id=tenant_id, email="user@example.com", role="viewer")
        )
        session.commit()

        with pytest.raises(tenant_guard.TenantGuardError):
            tenant_guard.require_role(session, str(tenant_id), str(user_id), ("admin",))
