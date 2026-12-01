"""A fake chat model for tests: no API key, no cost, and it records what it was sent."""

from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field


class ScriptedChatModel(BaseChatModel):
    """Returns the scripted replies in order, then "ok", and keeps every request it got.

    `calls[i]` is the list of messages sent on call i; `calls[i][0]` is the system message.
    """

    replies: list[AIMessage] = Field(default_factory=list)
    calls: list[list[BaseMessage]] = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def _generate(self, messages: list[BaseMessage], stop: Any = None, run_manager: Any = None, **kwargs: Any) -> ChatResult:
        self.calls.append(list(messages))
        reply = self.replies.pop(0) if self.replies else AIMessage(content="ok")
        return ChatResult(generations=[ChatGeneration(message=reply)])

    def bind_tools(self, tools: Any, **kwargs: Any) -> "ScriptedChatModel":
        # The fake ignores tools; tests script tool calls directly in `replies`.
        return self

    def system_text(self, call: int) -> str:
        """The system prompt text of one recorded call."""
        return self.calls[call][0].text
