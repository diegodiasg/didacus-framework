"""Agent base interface."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from wa_runtime.db.models import Conversation


@dataclass
class AgentContext:
    conversation: Conversation
    contact_wa_id: str
    inbound_message: dict[str, Any]


@dataclass
class AgentAction:
    type: Literal["send_text", "send_template"]
    payload: dict[str, Any]


@dataclass
class AgentResult:
    outgoing_actions: list[AgentAction] = field(default_factory=list)
    handoff: bool = False
    state_patch: dict[str, Any] = field(default_factory=dict)


class BaseAgent:
    name = "base"

    async def on_user_message(self, context: AgentContext) -> AgentResult:  # noqa: D401
        """Handle a user message and return actions."""
        raise NotImplementedError
