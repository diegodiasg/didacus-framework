"""WABA repository."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from wa_runtime.db.models import Waba


def get_by_meta_waba_id(session: Session, meta_waba_id: str) -> Waba | None:
    return session.execute(
        select(Waba).where(Waba.meta_waba_id == meta_waba_id)
    ).scalar_one_or_none()


def get_or_create_waba(session: Session, tenant_id, meta_waba_id: str) -> Waba:
    waba = get_by_meta_waba_id(session, meta_waba_id)
    if waba:
        return waba
    waba = Waba(tenant_id=tenant_id, meta_waba_id=meta_waba_id)
    session.add(waba)
    session.flush()
    return waba


def list_by_tenant(session: Session, tenant_id: str) -> list[Waba]:
    return list(
        session.execute(select(Waba).where(Waba.tenant_id == tenant_id).order_by(Waba.meta_waba_id))
        .scalars()
        .all()
    )
