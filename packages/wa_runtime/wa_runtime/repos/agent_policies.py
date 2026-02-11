"""Agent policy repository."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from wa_runtime.db.models import AgentPolicy


def _now_utc() -> datetime:
    return datetime.now(UTC)


def list_policies(session: Session, tenant_id: str) -> list[AgentPolicy]:
    return list(
        session.execute(
            select(AgentPolicy)
            .where(AgentPolicy.tenant_id == tenant_id)
            .order_by(AgentPolicy.phone_number_id.asc())
        )
        .scalars()
        .all()
    )


def get_policy(
    session: Session,
    *,
    tenant_id: str,
    phone_number_id: str | UUID | None,
) -> AgentPolicy | None:
    return session.execute(
        select(AgentPolicy).where(
            and_(
                AgentPolicy.tenant_id == tenant_id,
                AgentPolicy.phone_number_id == phone_number_id,
            )
        )
    ).scalar_one_or_none()


def resolve_policy(
    session: Session,
    *,
    tenant_id: str,
    phone_number_id: str | UUID | None,
) -> tuple[AgentPolicy | None, str | None]:
    if phone_number_id is not None:
        scoped = get_policy(session, tenant_id=tenant_id, phone_number_id=phone_number_id)
        if scoped:
            return scoped, "phone"
    default = get_policy(session, tenant_id=tenant_id, phone_number_id=None)
    if default:
        return default, "tenant"
    return None, None


def upsert_policy(
    session: Session,
    *,
    tenant_id: str,
    phone_number_id: str | UUID | None,
    agent_name: str,
    enabled: bool,
    settings: dict | None = None,
) -> AgentPolicy:
    policy = get_policy(session, tenant_id=tenant_id, phone_number_id=phone_number_id)
    now = _now_utc()
    if policy:
        policy.agent_name = agent_name
        policy.enabled = enabled
        policy.settings_json = settings or {}
        policy.updated_at = now
        session.add(policy)
        session.flush()
        return policy

    # SQLite does not enforce unique semantics for NULL in composite unique constraints.
    if phone_number_id is None:
        existing_default = get_policy(session, tenant_id=tenant_id, phone_number_id=None)
        if existing_default:
            existing_default.agent_name = agent_name
            existing_default.enabled = enabled
            existing_default.settings_json = settings or {}
            existing_default.updated_at = now
            session.add(existing_default)
            session.flush()
            return existing_default

    policy = AgentPolicy(
        tenant_id=tenant_id,
        phone_number_id=phone_number_id,
        agent_name=agent_name,
        enabled=enabled,
        settings_json=settings or {},
        created_at=now,
        updated_at=now,
    )
    session.add(policy)
    session.flush()
    return policy
