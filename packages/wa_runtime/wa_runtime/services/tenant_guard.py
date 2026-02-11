"""Tenant guard and RBAC utilities."""

from __future__ import annotations

import uuid
from collections.abc import Iterable

from sqlalchemy.orm import Session

from wa_runtime.db.models import TenantUser


class TenantGuardError(Exception):
    """Raised when tenant scoping or RBAC fails."""


def parse_tenant_id(tenant_id: str) -> uuid.UUID:
    try:
        return uuid.UUID(tenant_id)
    except ValueError as exc:
        raise TenantGuardError("Invalid tenant_id") from exc


def ensure_tenant_access(resource_tenant_id, tenant_id: str) -> None:
    if str(resource_tenant_id) != str(tenant_id):
        raise TenantGuardError("Forbidden")


def require_role(session: Session, tenant_id: str, actor_id: str, roles: Iterable[str]) -> None:
    user = session.query(TenantUser).filter_by(id=actor_id, tenant_id=tenant_id).one_or_none()
    if not user:
        raise TenantGuardError("Actor not found")
    if user.role not in roles:
        raise TenantGuardError("Insufficient role")
