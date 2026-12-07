"""Time each model call and each tool run, so a trace can say where a turn's seconds went.

StepTimer is a middleware on every agent (added in `build_main_agent`). It records the start time
and length of each model call, keyed by the reply's message ID, and of each tool run, keyed by its
tool call ID. It only records while `collect_timings` is active, which `agent/trace.py` `run_turn`
sets for one turn, so nothing piles up when no one reads the times. The model never sees them.

A model call's time includes what LangChain does inside the model node after the reply,
such as checking a subagent's structured reply (the reader's copy check).
A tool run's time includes the tool gate; for the `task` tool it is the whole subagent run.

A model call's entry also holds `context_limit`, the model's context window in input tokens
(agent/context_window.py), so the trace can say how full the window was.
"""

import time
import uuid
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.prebuilt.tool_node import ToolCallRequest
from langgraph.types import Command

from agent.context_window import context_limit

# "model:<message id>" or "tool:<tool call id>" -> {"started_at": ISO time, "seconds": float},
# and for a model call also "context_limit": int or None.
# LangGraph copies the context into its worker threads, and the dict is shared, so subagents and
# parallel tool calls write into the same one.
_TIMINGS: ContextVar[dict[str, dict[str, Any]] | None] = ContextVar("step_timings", default=None)


@contextmanager
def collect_timings() -> Iterator[dict[str, dict[str, Any]]]:
    """Record step times while inside the block, and give the dict they go into."""
    timings: dict[str, dict[str, Any]] = {}
    token = _TIMINGS.set(timings)
    try:
        yield timings
    finally:
        _TIMINGS.reset(token)


def model_key(message_id: str | None) -> str:
    return f"model:{message_id}"


def tool_key(tool_call_id: str | None) -> str:
    return f"tool:{tool_call_id}"


def _now() -> tuple[str, float]:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds"), time.perf_counter()


def _record(key: str, started_at: str, start: float, **extra: Any) -> None:
    timings = _TIMINGS.get()
    if timings is not None:
        timings[key] = {"started_at": started_at, "seconds": round(time.perf_counter() - start, 3), **extra}


def _record_model(request: ModelRequest, response: ModelResponse, started_at: str, start: float) -> None:
    if _TIMINGS.get() is None:
        return
    limit = context_limit(request.model)
    for message in response.result:
        if isinstance(message, AIMessage):
            if message.id is None:
                # LangGraph would give it an ID anyway when it is added to the state.
                message.id = str(uuid.uuid4())
            _record(model_key(message.id), started_at, start, context_limit=limit)


class StepTimer(AgentMiddleware):
    """Times each model call and each tool run of the agent it is on."""

    def wrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], ModelResponse],
    ) -> ModelResponse:
        started_at, start = _now()
        response = handler(request)
        _record_model(request, response, started_at, start)
        return response

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        started_at, start = _now()
        response = await handler(request)
        _record_model(request, response, started_at, start)
        return response

    def wrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], ToolMessage | Command],
    ) -> ToolMessage | Command:
        started_at, start = _now()
        try:
            return handler(request)
        finally:
            _record(tool_key(request.tool_call.get("id")), started_at, start)

    async def awrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], Awaitable[ToolMessage | Command]],
    ) -> ToolMessage | Command:
        started_at, start = _now()
        try:
            return await handler(request)
        finally:
            _record(tool_key(request.tool_call.get("id")), started_at, start)
