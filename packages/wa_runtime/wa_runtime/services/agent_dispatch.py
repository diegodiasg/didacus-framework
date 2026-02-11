"""Agent dispatch service."""

from __future__ import annotations

import asyncio
import os

from sqlalchemy import select

from wa_runtime.agents.base import AgentContext, BaseAgent
from wa_runtime.agents.echo_agent import EchoAgent
from wa_runtime.agents.openai_agent_stub import OpenAIAgentStub
from wa_runtime.db.models import AgentSession, Conversation
from wa_runtime.logging import get_logger
from wa_runtime.repos import agent_policies as agent_policy_repo
from wa_runtime.services import message_send
from wa_runtime.services.conversation_window import WindowClosedError

logger = get_logger(__name__)

_openai_stub = OpenAIAgentStub()
AGENT_REGISTRY: dict[str, BaseAgent] = {
    EchoAgent.name: EchoAgent(),
    OpenAIAgentStub.name: _openai_stub,
    # Backward compatibility for previous configuration values.
    "openai": _openai_stub,
}


def available_agents() -> list[dict[str, object]]:
    result: list[dict[str, object]] = []
    for name in sorted({EchoAgent.name, OpenAIAgentStub.name}):
        requires: list[str] = []
        if name == OpenAIAgentStub.name:
            requires.append("OPENAI_API_KEY")
        result.append(
            {
                "name": name,
                "enabled_by_default": False,
                "requirements": requires,
            }
        )
    return result


def _resolve_agent_name(session, conversation: Conversation) -> str | None:
    policy, scope = agent_policy_repo.resolve_policy(
        session,
        tenant_id=str(conversation.tenant_id),
        phone_number_id=conversation.phone_number_id,
    )
    if policy:
        if not policy.enabled:
            return None
        if policy.agent_name in AGENT_REGISTRY:
            return policy.agent_name
        logger.warning(
            "Unknown configured agent",
            extra={"agent_name": policy.agent_name, "scope": scope},
        )
        return None

    default_agent = os.getenv("DEFAULT_AGENT")
    if default_agent and default_agent in AGENT_REGISTRY:
        return default_agent
    return None


def _get_agent(session, conversation: Conversation) -> tuple[BaseAgent | None, AgentSession | None]:
    if conversation.current_agent_session_id:
        agent_session = session.execute(
            select(AgentSession).where(AgentSession.id == conversation.current_agent_session_id)
        ).scalar_one_or_none()
        if agent_session:
            return AGENT_REGISTRY.get(agent_session.agent_name), agent_session
        return None, None

    agent_name = _resolve_agent_name(session, conversation)
    if not agent_name:
        return None, None

    agent = AGENT_REGISTRY.get(agent_name)
    if not agent:
        return None, None

    agent_session = AgentSession(
        tenant_id=conversation.tenant_id,
        conversation_id=conversation.id,
        agent_name=agent_name,
        state_json={},
    )
    session.add(agent_session)
    session.flush()
    conversation.current_agent_session_id = agent_session.id
    session.add(conversation)
    return agent, agent_session


def dispatch_agent_if_enabled(session, conversation, contact, inbound_message: dict) -> None:
    agent, agent_session = _get_agent(session, conversation)
    if not agent or not agent_session:
        return

    context = AgentContext(
        conversation=conversation,
        contact_wa_id=contact.wa_id,
        inbound_message=inbound_message,
    )

    result = asyncio.run(agent.on_user_message(context))
    if result.state_patch:
        agent_session.state_json.update(result.state_patch)
        session.add(agent_session)

    for action in result.outgoing_actions:
        try:
            if action.type == "send_text":
                message_send.send_text(
                    session,
                    tenant_id=conversation.tenant_id,
                    phone_number_id=conversation.phone_number_id,
                    to_wa_id=contact.wa_id,
                    body=action.payload.get("text", ""),
                )
            if action.type == "send_template":
                message_send.send_template(
                    session,
                    tenant_id=conversation.tenant_id,
                    phone_number_id=conversation.phone_number_id,
                    to_wa_id=contact.wa_id,
                    template_name=action.payload.get("template_name", ""),
                    language_code=action.payload.get("language_code", "en_US"),
                    components=action.payload.get("components"),
                )
        except WindowClosedError:
            logger.warning("Window closed for agent message", extra={"agent": agent.name})
        except Exception as exc:  # noqa: BLE001
            # Agents are best-effort; never fail webhook processing due to outbound send errors.
            logger.exception(
                "Agent action failed",
                extra={"agent": agent.name, "action": action.type, "error": str(exc)[:200]},
            )

    if result.handoff:
        conversation.current_agent_session_id = None
        session.add(conversation)
