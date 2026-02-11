"""Tenant assets status endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import func, select
from wa_runtime.db.models import MetaCredential, PhoneNumber, Template, Waba

from apps.api.settings import ApiSettings

from .deps import enforce_role, get_db, require_actor_id, verify_api_key

router = APIRouter(prefix="/v1/assets", tags=["assets"])
settings = ApiSettings()


@router.get("/status")
async def asset_status(
    tenant_id: str = Query(...),
    meta_waba_id: str = Query(...),
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
) -> dict:
    verify_api_key(tenant_id, api_key, session)
    enforce_role(session, tenant_id, actor_id, ("viewer", "operator", "admin"))

    waba = session.execute(
        select(Waba).where(Waba.meta_waba_id == meta_waba_id)
    ).scalar_one_or_none()
    if not waba:
        raise HTTPException(status_code=404, detail="WABA not found")
    if str(waba.tenant_id) != str(tenant_id):
        raise HTTPException(status_code=403, detail="Forbidden")

    numbers = (
        session.execute(
            select(PhoneNumber)
            .where(PhoneNumber.tenant_id == tenant_id, PhoneNumber.waba_id == waba.id)
            .order_by(PhoneNumber.display_phone_number.asc())
        )
        .scalars()
        .all()
    )

    credential = session.execute(
        select(MetaCredential).where(
            MetaCredential.tenant_id == tenant_id, MetaCredential.is_active.is_(True)
        )
    ).scalar_one_or_none()

    template_total = session.execute(
        select(func.count()).select_from(Template).where(Template.tenant_id == tenant_id)
    ).scalar_one()
    template_synced = session.execute(
        select(func.count())
        .select_from(Template)
        .where(Template.tenant_id == tenant_id, Template.meta_template_id.is_not(None))
    ).scalar_one()

    return {
        "tenant_id": tenant_id,
        "meta_waba_id": meta_waba_id,
        "waba_uuid": str(waba.id),
        "phone_numbers_total": len(numbers),
        "phone_numbers": [
            {
                "id": str(p.id),
                "meta_phone_number_id": p.meta_phone_number_id,
                "display_phone_number": p.display_phone_number,
            }
            for p in numbers
        ],
        "token": {
            "status": credential.token_status if credential else None,
            "expires_at": credential.token_expires_at if credential else None,
            "last_validated_at": credential.last_validated_at if credential else None,
            "is_active": bool(credential) if credential else False,
        },
        "templates": {
            "total": int(template_total or 0),
            "synced": int(template_synced or 0),
        },
    }
