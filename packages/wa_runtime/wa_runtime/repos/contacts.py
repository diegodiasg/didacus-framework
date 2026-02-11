"""Contact repository."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from wa_runtime.db.models import Contact


def get_or_create_contact(
    session: Session, tenant_id, phone_number_id, wa_id: str
) -> Contact:
    contact = session.execute(
        select(Contact).where(
            Contact.tenant_id == tenant_id,
            Contact.phone_number_id == phone_number_id,
            Contact.wa_id == wa_id,
        )
    ).scalar_one_or_none()
    if contact:
        return contact
    contact = Contact(tenant_id=tenant_id, phone_number_id=phone_number_id, wa_id=wa_id)
    session.add(contact)
    session.flush()
    return contact
