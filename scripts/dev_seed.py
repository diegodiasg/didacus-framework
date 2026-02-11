"""Seed development data."""

from __future__ import annotations

import hashlib
import os
import uuid

from wa_runtime.db.models import (
    FlowDefinition,
    PhoneNumber,
    Tenant,
    TenantUser,
    Waba,
)
from wa_runtime.db.session import get_session
from wa_runtime.repos import meta_credentials as credential_repo
from wa_runtime.repos import phone_numbers as phone_repo
from wa_runtime.repos import wabas as waba_repo


def hash_api_key(tenant_id: str, api_key: str) -> str:
    raw = f"{tenant_id}:{api_key}".encode()
    return hashlib.sha256(raw).hexdigest()


def main() -> None:
    tenant_id = uuid.uuid4()
    api_key = os.getenv("DEV_TENANT_API_KEY", "dev-api-key")
    meta_waba_id = os.getenv("DEV_META_WABA_ID")
    if not meta_waba_id:
        meta_waba_id = f"demo_waba_{tenant_id.hex[:8]}"

    meta_phone_number_id = os.getenv("DEV_META_PHONE_NUMBER_ID")
    if not meta_phone_number_id:
        meta_phone_number_id = f"demo_phone_{tenant_id.hex[:8]}"
    display_phone_number = os.getenv("DEV_DISPLAY_PHONE_NUMBER", "+0000000000")

    with get_session() as session:
        tenant = Tenant(id=tenant_id, name="Demo Tenant")
        tenant.api_key_hash = hash_api_key(str(tenant_id), api_key)
        session.add(tenant)
        session.flush()

        actor_id = uuid.uuid4()
        tenant_user = TenantUser(
            id=actor_id,
            tenant_id=tenant_id,
            email="admin@example.com",
            role="admin",
            status="active",
        )
        session.add(tenant_user)
        session.flush()

        # Avoid unique conflicts if DEV_META_WABA_ID / DEV_META_PHONE_NUMBER_ID are set
        # to a static value.
        if waba_repo.get_by_meta_waba_id(session, meta_waba_id):
            meta_waba_id = f"{meta_waba_id}_{tenant_id.hex[:8]}"
        if phone_repo.get_by_meta_phone_number_id(session, meta_phone_number_id):
            meta_phone_number_id = f"{meta_phone_number_id}_{tenant_id.hex[:8]}"

        waba = Waba(id=uuid.uuid4(), tenant_id=tenant_id, meta_waba_id=meta_waba_id)
        phone_number = PhoneNumber(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            waba_id=waba.id,
            meta_phone_number_id=meta_phone_number_id,
            display_phone_number=display_phone_number,
        )
        session.add_all([waba, phone_number])
        session.flush()

        token = os.getenv("META_ACCESS_TOKEN", "")
        if token:
            credential_repo.upsert_token(session, tenant_id, token, waba_id=waba.id)

        sample_flow = FlowDefinition(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            name="welcome_flow",
            definition_json={
                "version": 1,
                "start": "node1",
                "nodes": {
                    "node1": {"type": "send_message", "text": "Welcome!"},
                    "node2": {"type": "wait_for_reply"},
                    "node3": {"type": "set_attribute", "key": "replied", "value": True},
                },
                "edges": [
                    {"from": "node1", "to": "node2"},
                    {"from": "node2", "to": "node3"},
                ],
            },
            is_active=True,
        )
        session.add(sample_flow)

    print(f"Seeded tenant_id: {tenant_id}")
    print(f"Seeded admin actor_id: {actor_id}")
    print(f"Seeded meta_waba_id: {meta_waba_id}")
    print(f"Seeded meta_phone_number_id: {meta_phone_number_id}")


if __name__ == "__main__":
    main()
