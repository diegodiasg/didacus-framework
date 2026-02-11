"""Echo agent implementation."""

from __future__ import annotations

from wa_runtime.agents.base import AgentAction, AgentContext, AgentResult, BaseAgent


class EchoAgent(BaseAgent):
    name = "echo"

    async def on_user_message(self, context: AgentContext) -> AgentResult:
        text = context.inbound_message.get("text", {}).get("body")
        if not text:
            text = context.inbound_message.get("normalized_text")
        if not text:
            text = "(no text)"
        reply = f"Echo: {text[:160]}"
        return AgentResult(
            outgoing_actions=[AgentAction(type="send_text", payload={"text": reply})]
        )
