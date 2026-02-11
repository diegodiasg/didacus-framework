"""Embedded signup service (scaffold)."""

from __future__ import annotations

import uuid
from typing import Any

import httpx

from wa_runtime.repos import meta_credentials as credential_repo
from wa_runtime.repos import onboarding as onboarding_repo
from wa_runtime.repos import phone_numbers as phone_repo
from wa_runtime.repos import wabas as waba_repo
from wa_runtime.services import asset_sync


class EmbeddedSignupError(Exception):
    """Raised when embedded signup fails or is invalid."""


def start_signup(
    session,
    tenant_id,
    app_id: str | None,
    redirect_uri: str | None,
    base_url: str,
    config_id: str | None = None,
    scopes: list[str] | None = None,
) -> dict[str, Any]:
    state_token = uuid.uuid4().hex
    onboarding_repo.create_session(session, tenant_id, state_token)

    missing = []
    if not app_id:
        missing.append("META_APP_ID")
    if not redirect_uri:
        missing.append("META_REDIRECT_URI")

    params = {
        "client_id": app_id or "",
        "redirect_uri": redirect_uri or "",
        "state": state_token,
        "response_type": "code",
    }
    if scopes:
        params["scope"] = ",".join(scopes)
    if config_id:
        params["config_id"] = config_id

    query = "&".join(f"{k}={v}" for k, v in params.items() if v)
    url = f"{base_url}?{query}" if query else base_url

    return {
        "state": state_token,
        "authorization_url": url,
        "missing": missing,
        "params": params,
    }


def exchange_code_for_token(
    token_url: str,
    app_id: str,
    app_secret: str,
    redirect_uri: str,
    code: str,
) -> dict[str, Any]:
    response = httpx.get(
        token_url,
        params={
            "client_id": app_id,
            "client_secret": app_secret,
            "redirect_uri": redirect_uri,
            "code": code,
        },
        timeout=10.0,
    )
    response.raise_for_status()
    return response.json()


def complete_signup(
    session,
    tenant_id,
    state_token: str,
    payload: dict[str, Any],
    token_url: str | None = None,
    app_id: str | None = None,
    app_secret: str | None = None,
    redirect_uri: str | None = None,
) -> dict[str, Any]:
    record = onboarding_repo.get_by_state_token(session, state_token)
    if not record or str(record.tenant_id) != str(tenant_id):
        raise EmbeddedSignupError("Invalid state token")

    error = payload.get("error")
    onboarding_repo.mark_completed(session, record, payload, error=error)

    meta_waba_id = payload.get("waba_id")
    if meta_waba_id:
        waba = waba_repo.get_or_create_waba(session, tenant_id, meta_waba_id)
        for phone in payload.get("phone_numbers", []) or []:
            phone_repo.get_or_create_phone_number(
                session,
                tenant_id=tenant_id,
                waba_id=waba.id,
                meta_phone_number_id=str(phone.get("id")),
                display_phone_number=phone.get("display_phone_number"),
            )

    code = payload.get("code")
    if code and token_url and app_id and app_secret and redirect_uri:
        token_response = exchange_code_for_token(
            token_url=token_url,
            app_id=app_id,
            app_secret=app_secret,
            redirect_uri=redirect_uri,
            code=code,
        )
        access_token = token_response.get("access_token")
        if access_token:
            credential_repo.upsert_token(session, tenant_id, access_token)
        return {"status": "ok", "waba_id": meta_waba_id, "token": "stored"}

    return {"status": "ok", "waba_id": meta_waba_id, "token": "skipped"}


async def sync_assets(
    session,
    tenant_id,
    meta_waba_id: str,
    graph_base_url: str | None = None,
    *,
    sync_templates: bool = False,
) -> dict[str, Any]:
    try:
        phone_result = await asset_sync.sync_phone_numbers_async(
            session=session,
            tenant_id=tenant_id,
            meta_waba_id=meta_waba_id,
            graph_base_url=graph_base_url,
        )
    except asset_sync.AssetSyncError as exc:
        raise EmbeddedSignupError(str(exc)) from exc

    result: dict[str, Any] = {"phone_numbers": phone_result}

    if sync_templates:
        from pydantic import ValidationError

        from wa_runtime.domain.webhooks import TemplateStatusUpdate
        from wa_runtime.repos import templates as template_repo
        from wa_runtime.services import template_service

        try:
            templates = await template_service.list_templates_async(
                session=session,
                tenant_id=tenant_id,
                waba_id=meta_waba_id,
                graph_base_url=graph_base_url,
            )
        except template_service.TemplateSyncError as exc:
            raise EmbeddedSignupError(str(exc)) from exc

        synced = 0
        errors = 0
        for item in templates:
            try:
                parsed = TemplateStatusUpdate.model_validate(item)
            except ValidationError:
                errors += 1
                continue
            template_repo.upsert_template(
                session=session,
                tenant_id=tenant_id,
                name=parsed.name,
                language=parsed.language_code,
                status=parsed.status,
                category=parsed.category,
                components=parsed.components,
                meta_template_id=parsed.id,
                payload=item,
            )
            synced += 1

        result["templates"] = {"synced": synced, "errors": errors, "total": len(templates)}

    return result
