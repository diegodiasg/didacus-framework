"""Tenant repository."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from wa_runtime.db.models import Tenant


def get_by_api_key_hash(session: Session, api_key_hash: str) -> Tenant | None:
    return session.execute(
        select(Tenant).where(Tenant.api_key_hash == api_key_hash)
    ).scalar_one_or_none()


def get_by_id(session: Session, tenant_id) -> Tenant | None:
    return session.execute(
        select(Tenant).where(Tenant.id == tenant_id)
    ).scalar_one_or_none()


def set_api_key_hash(session: Session, tenant: Tenant, api_key_hash: str) -> Tenant:
    tenant.api_key_hash = api_key_hash
    session.add(tenant)
    session.flush()
    return tenant
