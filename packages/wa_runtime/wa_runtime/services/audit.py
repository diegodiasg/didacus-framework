"""Audit logging utilities."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from wa_runtime.db.models import AuditLog


def hash_payload(payload: dict[str, Any] | None) -> str | None:
    if payload is None:
        return None
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def fingerprint(value: str, *, salt: str | None = None) -> str:
    """Hash a sensitive string for audit metadata (no plaintext storage).

    This is intended for values like end-user WA IDs, emails, etc., where you
    might want stable correlation without storing raw PII.
    """

    raw = f"{salt}:{value}" if salt else value
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def record_audit(
    session,
    tenant_id,
    actor_type: str,
    actor_id: str | None,
    action: str,
    resource_type: str | None = None,
    resource_id: str | None = None,
    phone_number_id=None,
    template_id=None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    payload_hash: str | None = None,
    correlation_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        tenant_id=tenant_id,
        actor_type=actor_type,
        actor_id=actor_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        phone_number_id=phone_number_id,
        template_id=template_id,
        ip_address=ip_address,
        user_agent=user_agent,
        payload_hash=payload_hash,
        correlation_id=correlation_id,
        metadata_json=metadata or {},
    )
    session.add(entry)
    session.flush()
    return entry
