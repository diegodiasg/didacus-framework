"""Tenant users repository."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from wa_runtime.db.models import TenantUser


def list_users(session: Session, tenant_id) -> list[TenantUser]:
    return list(
        session.execute(select(TenantUser).where(TenantUser.tenant_id == tenant_id))
        .scalars()
        .all()
    )


def get_user(session: Session, tenant_id, user_id) -> TenantUser | None:
    return (
        session.execute(
            select(TenantUser).where(
                TenantUser.id == user_id, TenantUser.tenant_id == tenant_id
            )
        )
        .scalars()
        .one_or_none()
    )


def create_user(
    session: Session,
    tenant_id,
    email: str,
    role: str = "viewer",
    status: str = "active",
) -> TenantUser:
    user = TenantUser(tenant_id=tenant_id, email=email, role=role, status=status)
    session.add(user)
    session.flush()
    return user


def update_user(
    session: Session,
    user: TenantUser,
    *,
    email: str | None = None,
    role: str | None = None,
    status: str | None = None,
) -> TenantUser:
    if email is not None:
        user.email = email
    if role is not None:
        user.role = role
    if status is not None:
        user.status = status
    session.add(user)
    return user


def delete_user(session: Session, user: TenantUser) -> None:
    session.delete(user)
