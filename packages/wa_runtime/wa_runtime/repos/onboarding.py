"""Embedded signup repository."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from wa_runtime.db.models import EmbeddedSignupSession


def create_session(session: Session, tenant_id, state_token: str) -> EmbeddedSignupSession:
    record = EmbeddedSignupSession(
        tenant_id=tenant_id,
        state_token=state_token,
        status="started",
        started_at=datetime.utcnow(),
        payload_json={},
    )
    session.add(record)
    session.flush()
    return record


def get_by_state_token(session: Session, state_token: str) -> EmbeddedSignupSession | None:
    return session.execute(
        select(EmbeddedSignupSession).where(EmbeddedSignupSession.state_token == state_token)
    ).scalar_one_or_none()


def mark_completed(
    session: Session,
    record: EmbeddedSignupSession,
    payload: dict,
    error: str | None = None,
) -> None:
    record.completed_at = datetime.utcnow()
    record.payload_json = payload
    record.status = "error" if error else "completed"
    record.error = error
    session.add(record)
