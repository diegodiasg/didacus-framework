"""WABA and phone number management endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel
from wa_runtime.repos import meta_credentials as credential_repo
from wa_runtime.repos import phone_numbers as phone_repo
from wa_runtime.repos import wabas as waba_repo
from wa_runtime.services import audit

from apps.api.settings import ApiSettings

from .deps import enforce_role, get_db, get_request_meta, require_actor_id, verify_api_key

router = APIRouter(prefix="/v1/wabas", tags=["wabas"])
settings = ApiSettings()


class BindWabaRequest(BaseModel):
    tenant_id: str
    meta_waba_id: str
    meta_phone_number_id: str
    display_phone_number: str | None = None
    access_token: str | None = None


@router.get("")
async def list_wabas(
    tenant_id: str = Query(...),
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
) -> list[dict[str, Any]]:
    verify_api_key(tenant_id, api_key, session)
    enforce_role(session, tenant_id, actor_id, ("viewer", "operator", "admin"))

    items: list[dict[str, Any]] = []
    for waba in waba_repo.list_by_tenant(session, tenant_id):
        numbers = phone_repo.list_by_waba(session, tenant_id, waba.id)
        items.append(
            {
                "id": str(waba.id),
                "meta_waba_id": waba.meta_waba_id,
                "phone_numbers": [
                    {
                        "id": str(number.id),
                        "meta_phone_number_id": number.meta_phone_number_id,
                        "display_phone_number": number.display_phone_number,
                    }
                    for number in numbers
                ],
            }
        )
    return items


@router.post("/bind")
async def bind_waba(
    body: BindWabaRequest,
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
    request_meta=Depends(get_request_meta),
) -> dict[str, Any]:
    verify_api_key(body.tenant_id, api_key, session)
    enforce_role(session, body.tenant_id, actor_id, ("admin",))

    existing_waba = waba_repo.get_by_meta_waba_id(session, body.meta_waba_id)
    if existing_waba and str(existing_waba.tenant_id) != str(body.tenant_id):
        raise HTTPException(status_code=403, detail="Meta WABA belongs to another tenant")
    waba = existing_waba or waba_repo.get_or_create_waba(session, body.tenant_id, body.meta_waba_id)

    existing_phone = phone_repo.get_by_meta_phone_number_id(session, body.meta_phone_number_id)
    if existing_phone and str(existing_phone.tenant_id) != str(body.tenant_id):
        raise HTTPException(status_code=403, detail="Meta phone number belongs to another tenant")

    if existing_phone:
        phone = existing_phone
        phone.waba_id = waba.id
        if body.display_phone_number is not None:
            phone.display_phone_number = body.display_phone_number
        session.add(phone)
        session.flush()
    else:
        phone = phone_repo.get_or_create_phone_number(
            session,
            tenant_id=body.tenant_id,
            waba_id=waba.id,
            meta_phone_number_id=body.meta_phone_number_id,
            display_phone_number=body.display_phone_number,
        )

    token_stored = False
    if body.access_token:
        credential_repo.upsert_token(session, body.tenant_id, body.access_token, waba_id=waba.id)
        token_stored = True

    audit.record_audit(
        session=session,
        tenant_id=body.tenant_id,
        actor_type="api",
        actor_id=actor_id,
        action="waba.bind",
        resource_type="waba",
        resource_id=str(waba.id),
        phone_number_id=phone.id,
        metadata={
            "meta_waba_id": body.meta_waba_id,
            "meta_phone_number_id": body.meta_phone_number_id,
            "token_stored": token_stored,
        },
        ip_address=request_meta.ip_address,
        user_agent=request_meta.user_agent,
        payload_hash=audit.hash_payload(
            {
                "tenant_id": body.tenant_id,
                "meta_waba_id": body.meta_waba_id,
                "meta_phone_number_id": body.meta_phone_number_id,
                "display_phone_number": body.display_phone_number,
            }
        ),
        correlation_id=request_meta.correlation_id,
    )
    return {
        "waba_id": str(waba.id),
        "meta_waba_id": waba.meta_waba_id,
        "phone_number_id": str(phone.id),
        "meta_phone_number_id": phone.meta_phone_number_id,
        "display_phone_number": phone.display_phone_number,
        "token_stored": token_stored,
    }

