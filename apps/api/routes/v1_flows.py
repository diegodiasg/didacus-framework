"""Flow and conversation endpoints (scaffold)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel
from wa_runtime.db.models import Conversation
from wa_runtime.repos.flows import get_flow_definition, list_flows
from wa_runtime.services import audit
from wa_runtime.services.flow_engine import start_flow

from apps.api.settings import ApiSettings

from .deps import enforce_role, get_db, get_request_meta, require_actor_id, verify_api_key

router = APIRouter(prefix="/v1", tags=["flows"])
settings = ApiSettings()


class StartFlowRequest(BaseModel):
    tenant_id: str
    conversation_id: str


@router.get("/flows")
async def list_flows_endpoint(
    tenant_id: str = Query(...),
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
):
    verify_api_key(tenant_id, api_key, session)
    enforce_role(session, tenant_id, actor_id, ("viewer", "operator", "admin"))
    return [
        {
            "id": str(flow.id),
            "name": flow.name,
            "is_active": bool(flow.is_active),
            "created_at": flow.created_at,
        }
        for flow in list_flows(session, tenant_id)
    ]


@router.post("/flows/{flow_id}/start")
async def start_flow_endpoint(
    flow_id: str,
    body: StartFlowRequest,
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
    request_meta=Depends(get_request_meta),
):
    verify_api_key(body.tenant_id, api_key, session)
    enforce_role(session, body.tenant_id, actor_id, ("operator", "admin"))
    flow = get_flow_definition(session, flow_id)
    if not flow:
        raise HTTPException(status_code=404, detail="Flow not found")
    if str(flow.tenant_id) != str(body.tenant_id):
        raise HTTPException(status_code=403, detail="Forbidden")
    try:
        run = start_flow(session, body.tenant_id, flow_id, body.conversation_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    audit.record_audit(
        session=session,
        tenant_id=body.tenant_id,
        actor_type="api",
        actor_id=actor_id,
        action="flow.start",
        resource_type="flow",
        resource_id=str(flow_id),
        metadata={"conversation_id": body.conversation_id},
        ip_address=request_meta.ip_address,
        user_agent=request_meta.user_agent,
        payload_hash=audit.hash_payload(body.model_dump()),
        correlation_id=request_meta.correlation_id,
    )
    return {"run_id": str(run.id), "status": run.status}


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: str,
    tenant_id: str = Query(...),
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
):
    verify_api_key(tenant_id, api_key, session)
    enforce_role(session, tenant_id, actor_id, ("viewer", "operator", "admin"))
    conversation = session.get(Conversation, conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if str(conversation.tenant_id) != str(tenant_id):
        raise HTTPException(status_code=403, detail="Forbidden")
    return {
        "id": str(conversation.id),
        "status": conversation.status,
        "last_inbound_at": conversation.last_inbound_at,
        "window_expires_at": conversation.window_expires_at,
        "current_flow_run_id": conversation.current_flow_run_id,
        "current_agent_session_id": conversation.current_agent_session_id,
    }
