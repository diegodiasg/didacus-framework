"""Template endpoints (scaffold)."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field, ValidationError
from wa_core.errors import WaApiError, WaCoreError
from wa_runtime.db.models import Template
from wa_runtime.domain.webhooks import TemplateStatusUpdate
from wa_runtime.repos import templates as template_repo
from wa_runtime.repos import wabas as waba_repo
from wa_runtime.services import audit, metrics, template_service

from apps.api.settings import ApiSettings

from .deps import enforce_role, get_db, get_request_meta, require_actor_id, verify_api_key

router = APIRouter(prefix="/v1/templates", tags=["templates"])
settings = ApiSettings()


class TemplateCreateRequest(BaseModel):
    tenant_id: str
    name: str
    language: str
    category: str | None = None
    components: list[dict] | None = None
    meta_template_id: str | None = None
    meta_waba_id: str | None = None
    status: str = Field(default="pending")
    sync_meta: bool = Field(default=False)


class TemplateUpdateRequest(BaseModel):
    name: str | None = None
    language: str | None = None
    category: str | None = None
    components: list[dict] | None = None
    status: str | None = None
    meta_template_id: str | None = None


@router.get("")
async def list_templates(
    tenant_id: str = Query(...),
    status: str | None = Query(default=None),
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
):
    verify_api_key(tenant_id, api_key, session)
    enforce_role(session, tenant_id, actor_id, ("viewer", "operator", "admin"))
    templates = template_repo.list_templates(session, tenant_id)
    if status:
        templates = [template for template in templates if template.status == status]
    return [
        {
            "id": str(template.id),
            "name": template.name,
            "language": template.language,
            "category": template.category,
            "status": template.status,
            "meta_template_id": template.meta_template_id,
            "components": template.components_json,
        }
        for template in templates
    ]


@router.get("/sync")
async def sync_templates(
    tenant_id: str = Query(...),
    meta_waba_id: str = Query(...),
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
    request_meta=Depends(get_request_meta),
):
    verify_api_key(tenant_id, api_key, session)
    enforce_role(session, tenant_id, actor_id, ("operator", "admin"))
    waba = waba_repo.get_by_meta_waba_id(session, meta_waba_id)
    if not waba or str(waba.tenant_id) != str(tenant_id):
        raise HTTPException(status_code=403, detail="Invalid WABA for tenant")

    try:
        templates = await template_service.list_templates_async(
            session=session,
            tenant_id=tenant_id,
            waba_id=meta_waba_id,
            graph_base_url=settings.meta_graph_base_url,
        )
    except template_service.TemplateSyncError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except WaApiError as exc:
        metrics.inc_meta_api_error(operation="templates.sync", status_code=exc.status_code)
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

    audit.record_audit(
        session=session,
        tenant_id=tenant_id,
        actor_type="api",
        actor_id=actor_id,
        action="template.sync",
        resource_type="waba",
        resource_id=str(meta_waba_id),
        metadata={
            "synced": synced,
            "errors": errors,
            "total": len(templates),
        },
        ip_address=request_meta.ip_address,
        user_agent=request_meta.user_agent,
        payload_hash=audit.hash_payload({"tenant_id": tenant_id, "meta_waba_id": meta_waba_id}),
        correlation_id=request_meta.correlation_id,
    )
    return {"synced": synced, "errors": errors, "total": len(templates)}


@router.get("/{template_id}")
async def get_template(
    template_id: uuid.UUID,
    tenant_id: str = Query(...),
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
):
    verify_api_key(tenant_id, api_key, session)
    enforce_role(session, tenant_id, actor_id, ("viewer", "operator", "admin"))
    template = session.get(Template, template_id)
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    if str(template.tenant_id) != str(tenant_id):
        raise HTTPException(status_code=403, detail="Forbidden")
    return {
        "id": str(template.id),
        "name": template.name,
        "language": template.language,
        "category": template.category,
        "status": template.status,
        "meta_template_id": template.meta_template_id,
        "components": template.components_json,
        "payload": template.payload_json,
    }


@router.post("")
async def create_template(
    body: TemplateCreateRequest,
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
    request_meta=Depends(get_request_meta),
) -> dict[str, Any]:
    verify_api_key(body.tenant_id, api_key, session)
    enforce_role(session, body.tenant_id, actor_id, ("operator", "admin"))

    meta_template_id = body.meta_template_id
    status = body.status
    payload = {
        "name": body.name,
        "language": body.language,
        "category": body.category,
        "components": body.components,
    }

    if body.sync_meta:
        if not body.meta_waba_id:
            raise HTTPException(status_code=400, detail="meta_waba_id is required")
        waba = waba_repo.get_by_meta_waba_id(session, body.meta_waba_id)
        if not waba or str(waba.tenant_id) != str(body.tenant_id):
            raise HTTPException(status_code=403, detail="Invalid WABA for tenant")
        try:
            response = await template_service.create_template_async(
                session=session,
                tenant_id=body.tenant_id,
                waba_id=body.meta_waba_id,
                payload=payload,
                graph_base_url=settings.meta_graph_base_url,
            )
        except template_service.TemplateSyncError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except WaApiError as exc:
            metrics.inc_meta_api_error(operation="templates.create", status_code=exc.status_code)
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
        meta_template_id = response.get("id") or meta_template_id
        status = response.get("status", status)

    template = template_repo.upsert_template(
        session=session,
        tenant_id=body.tenant_id,
        name=body.name,
        language=body.language,
        status=status,
        category=body.category,
        components=body.components,
        meta_template_id=meta_template_id,
        payload={"request": payload, "meta": {"status": status, "id": meta_template_id}},
    )
    template_repo.audit_template_action(
        session=session,
        tenant_id=body.tenant_id,
        actor_id=actor_id,
        action="template.create",
        template_id=template.id,
        metadata={"name": template.name, "status": template.status},
        ip_address=request_meta.ip_address,
        user_agent=request_meta.user_agent,
        payload_hash=audit.hash_payload(body.model_dump()),
        correlation_id=request_meta.correlation_id,
    )
    return {
        "id": str(template.id),
        "name": template.name,
        "language": template.language,
        "category": template.category,
        "status": template.status,
        "meta_template_id": template.meta_template_id,
    }


@router.patch("/{template_id}")
async def update_template(
    template_id: str,
    body: TemplateUpdateRequest,
    tenant_id: str = Query(...),
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
    request_meta=Depends(get_request_meta),
):
    verify_api_key(tenant_id, api_key, session)
    enforce_role(session, tenant_id, actor_id, ("operator", "admin"))
    template = session.get(Template, template_id)
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    if str(template.tenant_id) != str(tenant_id):
        raise HTTPException(status_code=403, detail="Forbidden")

    updates = body.model_dump(exclude_none=True)
    if "name" in updates:
        template.name = updates["name"]
    if "language" in updates:
        template.language = updates["language"]
    if "category" in updates:
        template.category = updates["category"]
    if "components" in updates:
        template.components_json = updates["components"]
    if "status" in updates:
        template.status = updates["status"]
    if "meta_template_id" in updates:
        template.meta_template_id = updates["meta_template_id"]

    payload = dict(template.payload_json or {})
    payload["manual_update"] = updates
    template.payload_json = payload
    session.add(template)
    template_repo.audit_template_action(
        session=session,
        tenant_id=tenant_id,
        actor_id=actor_id,
        action="template.update",
        template_id=template.id,
        metadata={"updates": updates},
        ip_address=request_meta.ip_address,
        user_agent=request_meta.user_agent,
        payload_hash=audit.hash_payload(body.model_dump()),
        correlation_id=request_meta.correlation_id,
    )

    return {
        "id": str(template.id),
        "name": template.name,
        "language": template.language,
        "category": template.category,
        "status": template.status,
        "meta_template_id": template.meta_template_id,
        "components": template.components_json,
    }


@router.delete("/{template_id}")
async def delete_template(
    template_id: str,
    tenant_id: str = Query(...),
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
    request_meta=Depends(get_request_meta),
):
    verify_api_key(tenant_id, api_key, session)
    enforce_role(session, tenant_id, actor_id, ("operator", "admin"))
    template = session.get(Template, template_id)
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    if str(template.tenant_id) != str(tenant_id):
        raise HTTPException(status_code=403, detail="Forbidden")
    template_repo.audit_template_action(
        session=session,
        tenant_id=tenant_id,
        actor_id=actor_id,
        action="template.delete",
        template_id=template.id,
        metadata={"name": template.name},
        ip_address=request_meta.ip_address,
        user_agent=request_meta.user_agent,
        payload_hash=audit.hash_payload({"template_id": template_id}),
        correlation_id=request_meta.correlation_id,
    )
    session.delete(template)
    return {"status": "deleted", "id": str(template.id)}
