"""Agent configuration endpoints."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel
from wa_runtime.repos import agent_policies as agent_policy_repo
from wa_runtime.repos import phone_numbers as phone_repo
from wa_runtime.services import agent_dispatch, audit

from apps.api.settings import ApiSettings

from .deps import enforce_role, get_db, get_request_meta, require_actor_id, verify_api_key

router = APIRouter(prefix="/v1/agents", tags=["agents"])
settings = ApiSettings()


class SetAgentConfigRequest(BaseModel):
    tenant_id: str
    scope: Literal["tenant", "phone"]
    phone_number_id: str | None = None
    agent_name: str | None = None
    enabled: bool = True
    settings: dict[str, Any] | None = None


def _serialize_policy(policy) -> dict[str, Any] | None:
    if not policy:
        return None
    return {
        "id": str(policy.id),
        "tenant_id": str(policy.tenant_id),
        "phone_number_id": str(policy.phone_number_id) if policy.phone_number_id else None,
        "agent_name": policy.agent_name,
        "enabled": bool(policy.enabled),
        "settings": policy.settings_json or {},
        "created_at": policy.created_at,
        "updated_at": policy.updated_at,
    }


@router.get("/available")
async def available_agents(
    tenant_id: str = Query(...),
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
) -> dict[str, Any]:
    verify_api_key(tenant_id, api_key, session)
    enforce_role(session, tenant_id, actor_id, ("viewer", "operator", "admin"))
    return {"items": agent_dispatch.available_agents()}


@router.get("/config")
async def get_agent_config(
    tenant_id: str = Query(...),
    phone_number_id: str | None = Query(default=None),
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
) -> dict[str, Any]:
    verify_api_key(tenant_id, api_key, session)
    enforce_role(session, tenant_id, actor_id, ("viewer", "operator", "admin"))

    if phone_number_id:
        phone = phone_repo.get_by_id(session, phone_number_id)
        if not phone:
            raise HTTPException(status_code=404, detail="Phone number not found")
        if str(phone.tenant_id) != str(tenant_id):
            raise HTTPException(status_code=403, detail="Forbidden")

    tenant_policy = agent_policy_repo.get_policy(
        session,
        tenant_id=tenant_id,
        phone_number_id=None,
    )
    phone_policy = None
    if phone_number_id:
        phone_policy = agent_policy_repo.get_policy(
            session,
            tenant_id=tenant_id,
            phone_number_id=phone_number_id,
        )
    effective_policy, effective_scope = agent_policy_repo.resolve_policy(
        session,
        tenant_id=tenant_id,
        phone_number_id=phone_number_id,
    )

    effective: dict[str, Any] | None = None
    if effective_policy:
        effective = _serialize_policy(effective_policy) or {}
        effective["scope"] = effective_scope

    return {
        "tenant_id": tenant_id,
        "phone_number_id": phone_number_id,
        "explicit": {
            "tenant": _serialize_policy(tenant_policy),
            "phone": _serialize_policy(phone_policy),
        },
        "effective": effective,
    }


@router.put("/config")
async def set_agent_config(
    body: SetAgentConfigRequest,
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
    request_meta=Depends(get_request_meta),
) -> dict[str, Any]:
    verify_api_key(body.tenant_id, api_key, session)
    enforce_role(session, body.tenant_id, actor_id, ("admin",))

    if body.scope == "phone":
        if not body.phone_number_id:
            raise HTTPException(
                status_code=400,
                detail="phone_number_id is required for scope=phone",
            )
        phone = phone_repo.get_by_id(session, body.phone_number_id)
        if not phone:
            raise HTTPException(status_code=404, detail="Phone number not found")
        if str(phone.tenant_id) != str(body.tenant_id):
            raise HTTPException(status_code=403, detail="Forbidden")
        target_phone_number_id = body.phone_number_id
    else:
        if body.phone_number_id:
            raise HTTPException(
                status_code=400,
                detail="phone_number_id is not allowed for scope=tenant",
            )
        target_phone_number_id = None

    existing = agent_policy_repo.get_policy(
        session,
        tenant_id=body.tenant_id,
        phone_number_id=target_phone_number_id,
    )
    target_agent_name = body.agent_name
    if not target_agent_name and not body.enabled:
        target_agent_name = existing.agent_name if existing else "echo"

    if not target_agent_name:
        raise HTTPException(status_code=400, detail="agent_name is required when enabled=true")
    if target_agent_name not in agent_dispatch.AGENT_REGISTRY:
        raise HTTPException(status_code=400, detail="Unknown agent_name")

    policy = agent_policy_repo.upsert_policy(
        session,
        tenant_id=body.tenant_id,
        phone_number_id=target_phone_number_id,
        agent_name=target_agent_name,
        enabled=body.enabled,
        settings=body.settings or {},
    )

    audit.record_audit(
        session=session,
        tenant_id=body.tenant_id,
        actor_type="api",
        actor_id=actor_id,
        action="agent.policy.set",
        resource_type="agent_policy",
        resource_id=str(policy.id),
        phone_number_id=policy.phone_number_id,
        metadata={
            "scope": body.scope,
            "agent_name": policy.agent_name,
            "enabled": policy.enabled,
        },
        ip_address=request_meta.ip_address,
        user_agent=request_meta.user_agent,
        payload_hash=audit.hash_payload(
            {
                "scope": body.scope,
                "phone_number_id": body.phone_number_id,
                "agent_name": body.agent_name,
                "enabled": body.enabled,
                "settings": body.settings,
            }
        ),
        correlation_id=request_meta.correlation_id,
    )

    effective_policy, effective_scope = agent_policy_repo.resolve_policy(
        session,
        tenant_id=body.tenant_id,
        phone_number_id=target_phone_number_id,
    )
    effective = _serialize_policy(effective_policy)
    if effective:
        effective["scope"] = effective_scope
    return {"policy": _serialize_policy(policy), "effective": effective}
