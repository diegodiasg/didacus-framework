"""Public message sending API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from wa_core.errors import WaApiError, WaCoreError
from wa_runtime.services import audit, message_ack, message_events, message_send, metrics
from wa_runtime.services.conversation_window import WindowClosedError

from apps.api.settings import ApiSettings

from .deps import enforce_role, get_db, get_request_meta, require_actor_id, verify_api_key

router = APIRouter(prefix="/v1/messages", tags=["messages"])
settings = ApiSettings()


class SendMessageRequest(BaseModel):
    tenant_id: str
    phone_number_id: str
    to_wa_id: str
    text: str


class SendTemplateRequest(BaseModel):
    tenant_id: str
    phone_number_id: str
    to_wa_id: str
    template_name: str
    language_code: str = Field(default="en_US")
    components: list[dict] | None = None


class MarkReadRequest(BaseModel):
    tenant_id: str
    phone_number_id: str
    message_id: str
    typing_indicator_type: Literal["text"] | None = None


@router.get("/events")
async def list_message_events(
    tenant_id: str = Query(...),
    phone_number_id: str | None = Query(default=None),
    wa_id: str | None = Query(default=None),
    direction: Literal["inbound", "outbound", "agent"] | None = Query(default=None),
    message_type: str | None = Query(default=None, alias="type"),
    since: datetime | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    include_payload: bool = Query(default=False),
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
) -> dict[str, Any]:
    verify_api_key(tenant_id, api_key, session)
    enforce_role(session, tenant_id, actor_id, ("viewer", "operator", "admin"))
    return message_events.list_message_events(
        session=session,
        tenant_id=tenant_id,
        phone_number_id=phone_number_id,
        wa_id=wa_id,
        direction=direction,
        message_type=message_type,
        since=since,
        limit=limit,
        include_payload=include_payload,
    )


@router.post("/send")
async def send_message(
    body: SendMessageRequest,
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
    request_meta=Depends(get_request_meta),
) -> dict[str, Any]:
    verify_api_key(body.tenant_id, api_key, session)
    enforce_role(session, body.tenant_id, actor_id, ("operator", "admin"))
    try:
        response = await message_send.send_text_async(
            session,
            tenant_id=body.tenant_id,
            phone_number_id=body.phone_number_id,
            to_wa_id=body.to_wa_id,
            body=body.text,
            graph_base_url=settings.meta_graph_base_url,
        )
        message_send.audit_message_action(
            session=session,
            tenant_id=body.tenant_id,
            actor_id=actor_id,
            action="message.send",
            phone_number_id=body.phone_number_id,
            metadata={
                "to_hash": audit.fingerprint(body.to_wa_id, salt=body.tenant_id),
                "type": "text",
            },
            ip_address=request_meta.ip_address,
            user_agent=request_meta.user_agent,
            payload_hash=audit.hash_payload(body.model_dump()),
            correlation_id=request_meta.correlation_id,
        )
        return response
    except WindowClosedError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except message_send.MessageSendError as exc:
        status = 403 if "tenant" in str(exc).lower() else 422
        raise HTTPException(status_code=status, detail=str(exc)) from exc
    except WaApiError as exc:
        metrics.inc_meta_api_error(operation="messages.send", status_code=exc.status_code)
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


@router.post("/send_template")
async def send_template(
    body: SendTemplateRequest,
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
    request_meta=Depends(get_request_meta),
) -> dict[str, Any]:
    verify_api_key(body.tenant_id, api_key, session)
    enforce_role(session, body.tenant_id, actor_id, ("operator", "admin"))
    try:
        response = await message_send.send_template_async(
            session,
            tenant_id=body.tenant_id,
            phone_number_id=body.phone_number_id,
            to_wa_id=body.to_wa_id,
            template_name=body.template_name,
            language_code=body.language_code,
            components=body.components,
            graph_base_url=settings.meta_graph_base_url,
        )
        message_send.audit_message_action(
            session=session,
            tenant_id=body.tenant_id,
            actor_id=actor_id,
            action="message.send_template",
            phone_number_id=body.phone_number_id,
            metadata={
                "to_hash": audit.fingerprint(body.to_wa_id, salt=body.tenant_id),
                "template_name": body.template_name,
                "language_code": body.language_code,
            },
            ip_address=request_meta.ip_address,
            user_agent=request_meta.user_agent,
            payload_hash=audit.hash_payload(body.model_dump()),
            correlation_id=request_meta.correlation_id,
        )
        return response
    except message_send.MessageSendError as exc:
        status = 403 if "tenant" in str(exc).lower() else 422
        raise HTTPException(status_code=status, detail=str(exc)) from exc
    except WaApiError as exc:
        metrics.inc_meta_api_error(operation="messages.send_template", status_code=exc.status_code)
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


@router.post("/mark_read")
async def mark_read(
    body: MarkReadRequest,
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
    request_meta=Depends(get_request_meta),
) -> dict[str, Any]:
    verify_api_key(body.tenant_id, api_key, session)
    enforce_role(session, body.tenant_id, actor_id, ("operator", "admin"))
    try:
        response = await message_ack.mark_read_async(
            session,
            tenant_id=body.tenant_id,
            phone_number_id=body.phone_number_id,
            message_id=body.message_id,
            typing_indicator_type=body.typing_indicator_type,
            graph_base_url=settings.meta_graph_base_url,
        )
        message_send.audit_message_action(
            session=session,
            tenant_id=body.tenant_id,
            actor_id=actor_id,
            action="message.mark_read",
            phone_number_id=body.phone_number_id,
            metadata={
                "message_id_hash": audit.fingerprint(body.message_id),
                "typing_indicator_type": body.typing_indicator_type,
            },
            ip_address=request_meta.ip_address,
            user_agent=request_meta.user_agent,
            payload_hash=audit.hash_payload(body.model_dump()),
            correlation_id=request_meta.correlation_id,
        )
        return response
    except message_ack.MessageAckError as exc:
        status = 403 if "tenant" in str(exc).lower() else 422
        raise HTTPException(status_code=status, detail=str(exc)) from exc
    except WaApiError as exc:
        metrics.inc_meta_api_error(operation="messages.mark_read", status_code=exc.status_code)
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
