"""Public media upload API."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from wa_core.errors import WaApiError, WaCoreError
from wa_runtime.services import audit, media_service, metrics

from apps.api.settings import ApiSettings

from .deps import enforce_role, get_db, get_request_meta, require_actor_id, verify_api_key

router = APIRouter(prefix="/v1/media", tags=["media"])
settings = ApiSettings()


@router.post("/upload")
async def upload_media(
    tenant_id: str = Form(...),
    phone_number_id: str = Form(...),
    file: UploadFile = File(...),
    mime_type: str | None = Form(default=None),
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
    request_meta=Depends(get_request_meta),
) -> dict[str, Any]:
    verify_api_key(tenant_id, api_key, session)
    enforce_role(session, tenant_id, actor_id, ("operator", "admin"))

    mt = mime_type or file.content_type or "application/octet-stream"
    filename = file.filename or "upload.bin"
    file_bytes = await file.read()
    try:
        response = await media_service.upload_media_async(
            session,
            tenant_id=tenant_id,
            phone_number_id=phone_number_id,
            file_bytes=file_bytes,
            mime_type=mt,
            filename=filename,
            graph_base_url=settings.meta_graph_base_url,
        )
        audit.record_audit(
            session=session,
            tenant_id=tenant_id,
            actor_type="api",
            actor_id=actor_id,
            action="media.upload",
            resource_type="media",
            resource_id=response.get("media_id"),
            phone_number_id=phone_number_id,
            metadata={"mime_type": mt, "filename": filename, "size_bytes": len(file_bytes)},
            ip_address=request_meta.ip_address,
            user_agent=request_meta.user_agent,
            payload_hash=audit.hash_payload({"mime_type": mt, "filename": filename}),
            correlation_id=request_meta.correlation_id,
        )
        return response
    except media_service.MediaServiceError as exc:
        status = 403 if "tenant" in str(exc).lower() else 422
        raise HTTPException(status_code=status, detail=str(exc)) from exc
    except WaApiError as exc:
        metrics.inc_meta_api_error(operation="media.upload", status_code=exc.status_code)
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
