"""Phone number repository."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from wa_runtime.db.models import PhoneNumber


def get_by_meta_phone_number_id(
    session: Session, meta_phone_number_id: str
) -> PhoneNumber | None:
    return session.execute(
        select(PhoneNumber).where(PhoneNumber.meta_phone_number_id == meta_phone_number_id)
    ).scalar_one_or_none()


def get_by_id(session: Session, phone_number_id) -> PhoneNumber | None:
    return session.execute(
        select(PhoneNumber).where(PhoneNumber.id == phone_number_id)
    ).scalar_one_or_none()


def get_or_create_phone_number(
    session: Session,
    tenant_id,
    waba_id,
    meta_phone_number_id: str,
    display_phone_number: str | None = None,
) -> PhoneNumber:
    phone = get_by_meta_phone_number_id(session, meta_phone_number_id)
    if phone:
        return phone
    phone = PhoneNumber(
        tenant_id=tenant_id,
        waba_id=waba_id,
        meta_phone_number_id=meta_phone_number_id,
        display_phone_number=display_phone_number,
    )
    session.add(phone)
    session.flush()
    return phone


def list_by_waba(session: Session, tenant_id: str, waba_id) -> list[PhoneNumber]:
    return list(
        session.execute(
            select(PhoneNumber)
            .where(PhoneNumber.tenant_id == tenant_id, PhoneNumber.waba_id == waba_id)
            .order_by(PhoneNumber.display_phone_number.asc())
        )
        .scalars()
        .all()
    )
