"""Media objects repository."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from wa_runtime.db.models import MediaObject


def get_by_meta_media_id(session: Session, meta_media_id: str) -> MediaObject | None:
    return session.execute(
        select(MediaObject).where(MediaObject.meta_media_id == meta_media_id)
    ).scalar_one_or_none()


def get_or_create_media_object(
    session: Session,
    *,
    tenant_id,
    phone_number_id,
    meta_media_id: str,
    mime_type: str | None = None,
    sha256: str | None = None,
    size_bytes: int | None = None,
    original_filename: str | None = None,
) -> MediaObject:
    existing = get_by_meta_media_id(session, meta_media_id)
    if existing:
        return existing
    obj = MediaObject(
        tenant_id=tenant_id,
        phone_number_id=phone_number_id,
        meta_media_id=meta_media_id,
        mime_type=mime_type,
        sha256=sha256,
        size_bytes=size_bytes,
        original_filename=original_filename,
    )
    session.add(obj)
    session.flush()
    return obj

