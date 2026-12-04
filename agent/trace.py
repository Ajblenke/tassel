"""Run one student turn and, if asked, report every tool call as it happens.

The trace shows which agent called which tool, with what arguments, and what came back,
including the tool gate's refusals. It costs no tokens: it only reports what already ran,
and the model never sees it. Subagents' calls are included, because the turn is streamed
with `subgraphs=True`; Deep Agents names each subagent's messages after the subagent.
"""

import json
from collections.abc import Callable
from typing import Any

from langchain_core.messages import AIMessage, ToolMessage

MAX_TRACE_CHARS = 200


def _short(text: str) -> str:
    text = text.replace("\n", " | ")
    return text if len(text) <= MAX_TRACE_CHARS else text[:MAX_TRACE_CHARS] + "..."


def trace_lines(namespace: tuple[str, ...], update: dict[str, Any], names: dict[tuple[str, ...], str]) -> list[str]:
    """Lines for one streamed update. `names` remembers which agent runs in each namespace."""
    lines = []
    for node, change in update.items():
        messages = change.get("messages") if isinstance(change, dict) else None
        if not isinstance(messages, list):
            continue
        for message in messages:
            if isinstance(message, AIMessage) and message.tool_calls:
                agent = message.name or names.get(namespace) or ("main" if namespace == () else "subagent")
                names[namespace] = agent
                for call in message.tool_calls:
                    lines.append(f"[{agent}] calls {call['name']} {_short(json.dumps(call['args'], ensure_ascii=False))}")
            elif isinstance(message, ToolMessage) and node == "tools":
                agent = names.get(namespace, "main")
                text = message.text
                if message.status == "error" and "permission denied" in text:
                    lines.append(f"[{agent}] DENIED {message.name}: {_short(text)}")
                elif message.status == "error":
                    lines.append(f"[{agent}] ERROR {message.name}: {_short(text)}")
                else:
                    lines.append(f"[{agent}] {message.name} returned {len(text)} chars: {_short(text)}")
    return lines


def run_turn(
    agent: Any,
    text: str,
    *,
    context: Any,
    config: dict[str, Any],
    trace: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Send one student message and return the final state, as `agent.invoke` would.

    With `trace`, call it with one line per tool call and per tool result, in order.
    """
    final: dict[str, Any] = {}
    names: dict[tuple[str, ...], str] = {}
    for namespace, mode, chunk in agent.stream(
        {"messages": [{"role": "user", "content": text}]},
        context=context,
        config=config,
        stream_mode=["updates", "values"],
        subgraphs=True,
    ):
        if mode == "values":
            if namespace == ():
                final = chunk
        elif trace is not None and isinstance(chunk, dict):
            for line in trace_lines(namespace, chunk, names):
                trace(line)
    return final
