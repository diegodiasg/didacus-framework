"""API dependencies."""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Generator
from dataclasses import dataclass

from fastapi import Header, HTTPException, Request
from sqlalchemy.orm import Session
from wa_runtime.db.session import SessionLocal
from wa_runtime.logging import get_correlation_id
from wa_runtime.repos.tenants import get_by_id
from wa_runtime.services import tenant_guard


def get_db() -> Generator[Session, None, None]:
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def hash_api_key(tenant_id: str, api_key: str) -> str:
    raw = f"{tenant_id}:{api_key}".encode()
    return hashlib.sha256(raw).hexdigest()


def _parse_tenant_id(tenant_id: str) -> uuid.UUID:
    try:
        return uuid.UUID(tenant_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid tenant_id") from exc


def verify_api_key(
    tenant_id: str, api_key: str | None, session: Session
) -> None:
    if not api_key:
        raise HTTPException(status_code=401, detail="Missing API key")
    tenant_uuid = _parse_tenant_id(tenant_id)
    tenant = get_by_id(session, tenant_uuid)
    if not tenant or not tenant.api_key_hash:
        raise HTTPException(status_code=401, detail="Invalid API key")
    expected = hash_api_key(str(tenant_id), api_key)
    if expected != tenant.api_key_hash:
        raise HTTPException(status_code=401, detail="Invalid API key")


def get_actor_id(actor_id: str | None = Header(default=None, alias="X-Actor-Id")) -> str | None:
    return actor_id


def require_actor_id(
    actor_id: str | None = Header(default=None, alias="X-Actor-Id"),
) -> str:
    if not actor_id:
        raise HTTPException(status_code=401, detail="Missing X-Actor-Id")
    try:
        uuid.UUID(actor_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid actor_id") from exc
    return actor_id


def enforce_role(
    session: Session,
    tenant_id: str,
    actor_id: str,
    roles: tuple[str, ...],
) -> None:
    try:
        tenant_guard.require_role(session, tenant_id, actor_id, roles)
    except tenant_guard.TenantGuardError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@dataclass
class RequestMeta:
    ip_address: str | None
    user_agent: str | None
    correlation_id: str | None


def get_request_meta(request: Request) -> RequestMeta:
    client = request.client
    return RequestMeta(
        ip_address=client.host if client else None,
        user_agent=request.headers.get("user-agent"),
        correlation_id=request.headers.get("x-correlation-id") or get_correlation_id(),
    )
