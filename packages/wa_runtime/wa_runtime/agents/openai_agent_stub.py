"""OpenAI agent stub (disabled unless OPENAI_API_KEY is set)."""

from __future__ import annotations

import os

from wa_runtime.agents.base import AgentAction, AgentContext, AgentResult, BaseAgent


class OpenAIAgentStub(BaseAgent):
    name = "openai_stub"

    async def on_user_message(self, context: AgentContext) -> AgentResult:
        if not os.getenv("OPENAI_API_KEY"):
            return AgentResult()
        # Stub response. Integrate with OpenAI API here.
        return AgentResult(
            outgoing_actions=[
                AgentAction(
                    type="send_text",
                    payload={
                        "text": "(OpenAI stub) This is a placeholder response.",
                    },
                )
            ]
        )
