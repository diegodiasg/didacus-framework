"""Embedded signup onboarding endpoints (scaffold)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from wa_core.errors import WaApiError, WaCoreError
from wa_runtime.services import audit, embedded_signup, metrics

from apps.api.settings import ApiSettings

from .deps import enforce_role, get_db, get_request_meta, require_actor_id, verify_api_key

router = APIRouter(prefix="/v1/onboarding", tags=["onboarding"])
settings = ApiSettings()


class EmbeddedSignupStartRequest(BaseModel):
    tenant_id: str
    redirect_uri: str | None = None
    config_id: str | None = None
    scopes: list[str] | None = None


class EmbeddedSignupCallbackRequest(BaseModel):
    tenant_id: str
    state: str
    code: str | None = None
    error: str | None = None
    waba_id: str | None = None
    phone_numbers: list[dict] | None = None
    raw_payload: dict = Field(default_factory=dict)


class EmbeddedSignupSyncRequest(BaseModel):
    tenant_id: str
    meta_waba_id: str
    sync_templates: bool = Field(default=False)


@router.post("/embedded-signup/start")
async def embedded_signup_start(
    body: EmbeddedSignupStartRequest,
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
    request_meta=Depends(get_request_meta),
):
    verify_api_key(body.tenant_id, api_key, session)
    enforce_role(session, body.tenant_id, actor_id, ("admin",))
    result = embedded_signup.start_signup(
        session=session,
        tenant_id=body.tenant_id,
        app_id=settings.meta_app_id,
        redirect_uri=body.redirect_uri or settings.meta_redirect_uri,
        base_url=settings.meta_embedded_signup_base_url,
        config_id=body.config_id or settings.meta_embedded_signup_config_id,
        scopes=body.scopes,
    )
    audit.record_audit(
        session=session,
        tenant_id=body.tenant_id,
        actor_type="api",
        actor_id=actor_id,
        action="onboarding.start",
        resource_type="embedded_signup",
        resource_id=result.get("state"),
        metadata={"config_id": body.config_id, "scopes": body.scopes},
        ip_address=request_meta.ip_address,
        user_agent=request_meta.user_agent,
        payload_hash=audit.hash_payload(body.model_dump()),
        correlation_id=request_meta.correlation_id,
    )
    return result


@router.post("/embedded-signup/callback")
async def embedded_signup_callback(
    body: EmbeddedSignupCallbackRequest,
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
    request_meta=Depends(get_request_meta),
):
    verify_api_key(body.tenant_id, api_key, session)
    enforce_role(session, body.tenant_id, actor_id, ("admin",))
    payload = {
        "code": body.code,
        "error": body.error,
        "waba_id": body.waba_id,
        "phone_numbers": body.phone_numbers,
        "raw": body.raw_payload,
    }
    try:
        result = embedded_signup.complete_signup(
            session=session,
            tenant_id=body.tenant_id,
            state_token=body.state,
            payload=payload,
            token_url=settings.meta_oauth_token_url,
            app_id=settings.meta_app_id,
            app_secret=settings.meta_app_secret,
            redirect_uri=settings.meta_redirect_uri,
        )
        audit.record_audit(
            session=session,
            tenant_id=body.tenant_id,
            actor_type="api",
            actor_id=actor_id,
            action="onboarding.callback",
            resource_type="embedded_signup",
            resource_id=body.state,
            metadata={"waba_id": body.waba_id, "error": body.error},
            ip_address=request_meta.ip_address,
            user_agent=request_meta.user_agent,
            payload_hash=audit.hash_payload(body.model_dump()),
            correlation_id=request_meta.correlation_id,
        )
        return result
    except embedded_signup.EmbeddedSignupError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/embedded-signup/sync-assets")
async def embedded_signup_sync_assets(
    body: EmbeddedSignupSyncRequest,
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
    request_meta=Depends(get_request_meta),
):
    verify_api_key(body.tenant_id, api_key, session)
    enforce_role(session, body.tenant_id, actor_id, ("admin",))
    try:
        result = await embedded_signup.sync_assets(
            session=session,
            tenant_id=body.tenant_id,
            meta_waba_id=body.meta_waba_id,
            graph_base_url=settings.meta_graph_base_url,
            sync_templates=body.sync_templates,
        )
        audit.record_audit(
            session=session,
            tenant_id=body.tenant_id,
            actor_type="api",
            actor_id=actor_id,
            action="onboarding.sync_assets",
            resource_type="waba",
            resource_id=body.meta_waba_id,
            metadata={
                "synced_phone_numbers": len(result.get("phone_numbers", [])),
                "synced_templates": int(result.get("templates", {}).get("synced", 0)),
                "sync_templates": body.sync_templates,
            },
            ip_address=request_meta.ip_address,
            user_agent=request_meta.user_agent,
            payload_hash=audit.hash_payload(body.model_dump()),
            correlation_id=request_meta.correlation_id,
        )
    except embedded_signup.EmbeddedSignupError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except WaApiError as exc:
        metrics.inc_meta_api_error(operation="onboarding.sync_assets", status_code=exc.status_code)
        raise HTTPException(
            status_code=502,
            detail={
                "message": "Meta API error",
                "meta_status_code": exc.status_code,
                "meta_error": exc.payload.get("error") or exc.payload,
            },
        ) from exc
    except WaCoreError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return result
