"""Minimal flow engine."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select

from wa_runtime.db.models import Conversation, FlowDefinition, FlowRun
from wa_runtime.logging import get_logger
from wa_runtime.repos import flows as flow_repo
from wa_runtime.services import message_send
from wa_runtime.services.conversation_window import WindowClosedError

logger = get_logger(__name__)


def start_flow(session, tenant_id, flow_id, conversation_id) -> FlowRun:
    flow = flow_repo.get_flow_definition(session, flow_id)
    if not flow:
        raise ValueError("Flow not found")

    conversation = session.get(Conversation, conversation_id)
    if not conversation or str(conversation.tenant_id) != str(tenant_id):
        raise ValueError("Conversation not found for tenant")

    run = flow_repo.create_flow_run(
        session,
        tenant_id=tenant_id,
        flow_id=flow_id,
        conversation_id=conversation_id,
        state={"current_node_id": flow.definition_json.get("start")},
    )
    conversation.current_flow_run_id = run.id
    session.add(conversation)
    return run


def advance_flow(session, conversation: Conversation, inbound_message: dict[str, Any]) -> None:
    if not conversation.current_flow_run_id:
        return
    run = session.execute(
        select(FlowRun).where(FlowRun.id == conversation.current_flow_run_id)
    ).scalar_one_or_none()
    if not run:
        return

    flow = session.execute(
        select(FlowDefinition).where(FlowDefinition.id == run.flow_id)
    ).scalar_one()
    nodes = flow.definition_json.get("nodes", {})
    current_node_id = run.state_json.get("current_node_id")
    if not current_node_id:
        return

    node = nodes.get(current_node_id, {})
    node_type = node.get("type")
    next_node = _resolve_next_node(flow.definition_json, current_node_id)

    if node_type == "wait_for_reply":
        _set_current_node(run, next_node)
        session.add(run)
        return

    if node_type == "send_message":
        to_wa_id = inbound_message.get("from")
        if to_wa_id:
            try:
                message_send.send_text(
                    session,
                    tenant_id=conversation.tenant_id,
                    phone_number_id=conversation.phone_number_id,
                    to_wa_id=to_wa_id,
                    body=node.get("text", ""),
                )
            except WindowClosedError:
                logger.warning(
                    "Window closed for flow message",
                    extra={"conversation_id": conversation.id},
                )
        _set_current_node(run, next_node)
        session.add(run)
        return

    if node_type == "set_attribute":
        key = node.get("key")
        value = node.get("value")
        if key:
            state = dict(run.state_json or {})
            attributes = dict(state.get("attributes", {}))
            attributes[key] = value
            state["attributes"] = attributes
            run.state_json = state
        _set_current_node(run, next_node)
        session.add(run)
        return

    if node_type == "call_agent":
        _set_current_node(run, next_node)
        session.add(run)
        return


def _resolve_next_node(
    definition: dict[str, Any], current_node_id: str | None
) -> str | None:
    if not current_node_id:
        return None
    nodes = definition.get("nodes", {})
    node = nodes.get(current_node_id, {})
    if "next" in node:
        return node.get("next")
    edges = definition.get("edges", [])
    for edge in edges:
        if edge.get("from") == current_node_id:
            return edge.get("to")
    return None


def _set_current_node(run: FlowRun, next_node: str | None) -> None:
    state = dict(run.state_json or {})
    state["current_node_id"] = next_node
    run.state_json = state
