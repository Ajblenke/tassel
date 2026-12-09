"""Run one student turn and, if asked, report every tool call as it happens.

The trace shows which agent called which tool, with what arguments, and what came back,
including the tool gate's refusals. It costs no tokens: it only reports what already ran,
and the model never sees it. Subagents' calls are included, because the turn is streamed
with `subgraphs=True`; Deep Agents names each subagent's messages after the subagent.

A run can also ask for steps: one dict per model reply and per tool result, with the full text
up to MAX_STEP_CHARS, each model reply's tokens, the files a grep step quoted (`files`), and each step's `started_at` and `seconds`
(the model call or the tool run, timed by agent/timing.py; None when it wasn't timed).
A model step also has `context_tokens` (the prompt's input tokens, cached ones included), `context_limit`
(the model's context window) and `context_pct`, each None when unknown (agent/context_window.py).
A tool step screened by the guard (agent/guard.py, the guard screen prototype) also has `guard`: its verdicts,
each with its seconds and tokens; the text trace shows them as "[guard]" lines.
The gold runner keeps them in its run file.
"""

import json
import re
from collections.abc import Callable
from typing import Any

from langchain_core.messages import AIMessage, RemoveMessage, ToolMessage

from agent.context_window import context_pct, pct_note
from agent.timing import collect_timings, model_key, tool_key

MAX_TRACE_CHARS = 200
MAX_STEP_CHARS = 4000
# A grep result in "content" mode names each file on a line of its own, "/path:", before its matching lines.
# "files_with_matches" lists paths with no colon, and "count" gives "/path: 3", so neither matches.
GREP_FILE_LINE = re.compile(r"^(/[^\n]*?):$", re.MULTILINE)


def _short(text: str) -> str:
    text = text.replace("\n", " | ")
    return text if len(text) <= MAX_TRACE_CHARS else text[:MAX_TRACE_CHARS] + "..."


def _agent_of(message: AIMessage, namespace: tuple[str, ...], names: dict[tuple[str, ...], str]) -> str:
    return message.name or names.get(namespace) or ("main" if namespace == () else "subagent")


def _tool_status(message: ToolMessage) -> str:
    """ok, error, or denied (a tool gate refusal)."""
    if message.status == "error":
        return "denied" if "permission denied" in message.text else "error"
    return "ok"


def _tokens(message: AIMessage) -> dict[str, int]:
    """One model reply's tokens, with the KEYS of agent/usage.py."""
    usage = message.usage_metadata or {}
    return {
        "input_tokens": int(usage.get("input_tokens", 0)),
        "cached_input_tokens": int((usage.get("input_token_details") or {}).get("cache_read", 0)),
        "output_tokens": int(usage.get("output_tokens", 0)),
        "reasoning_tokens": int((usage.get("output_token_details") or {}).get("reasoning", 0)),
        "total_tokens": int(usage.get("total_tokens", 0)),
    }


def only_new_messages(update: dict[str, Any], seen: set[str]) -> dict[str, Any]:
    """The update without messages already reported, so each message is traced once.

    When LangChain answers an unreadable tool call, the model node rewrites the whole history:
    a "remove all" marker, then every message again. Messages are matched by ID; one without an ID is kept.
    """
    out: dict[str, Any] = {}
    for node, change in update.items():
        messages = change.get("messages") if isinstance(change, dict) else None
        if isinstance(messages, list):
            fresh = []
            for message in messages:
                if isinstance(message, RemoveMessage) or (message.id is not None and message.id in seen):
                    continue
                if message.id is not None:
                    seen.add(message.id)
                fresh.append(message)
            change = {**change, "messages": fresh}
        out[node] = change
    return out


def _timing(timings: dict[str, dict[str, Any]] | None, key: str) -> dict[str, Any]:
    found = (timings or {}).get(key) or {}
    return {"started_at": found.get("started_at"), "seconds": found.get("seconds")}


def guard_verdicts(timings: dict[str, dict[str, Any]] | None, tool_call_id: str | None) -> list[dict[str, Any]]:
    """The guard's verdicts on one tool call (agent/guard.py), or [] when it wasn't screened."""
    return list(((timings or {}).get(f"guard:{tool_call_id}") or {}).get("verdicts", []))


def guard_line(agent: str, tool: str | None, verdict: dict[str, Any]) -> str:
    seconds = verdict.get("seconds")
    took = " [cached]" if verdict.get("cached") else (f" [{seconds:.2f} s]" if isinstance(seconds, (int, float)) else "")
    return f"[{agent}] [guard] {verdict.get('kind')} {tool} -> {verdict.get('verdict')}: {_short(str(verdict.get('reason') or ''))}{took}"


def grep_files(text: str) -> list[str]:
    """The files whose lines a "content" grep result quotes, read from its whole text."""
    return GREP_FILE_LINE.findall(text)


def _context(message: AIMessage, timings: dict[str, dict[str, Any]] | None) -> dict[str, Any]:
    """How full the model's context window was on the call that made this reply."""
    tokens = int(message.usage_metadata.get("input_tokens", 0)) if message.usage_metadata else None
    limit = ((timings or {}).get(model_key(message.id)) or {}).get("context_limit")
    return {"context_tokens": tokens, "context_limit": limit, "context_pct": context_pct(tokens, limit)}


def _seconds_note(timings: dict[str, dict[str, Any]] | None, key: str, message: AIMessage | None = None) -> str:
    """" [1.23 s]", for the end of a trace line, or "" when the step wasn't timed.

    With the model reply `message`, it also says how full the context window was: " [1.23 s, ctx 14%]".
    It goes at the end so readers of the lines (webapp/server.py, webapp/static/app.js) still match their start.
    """
    seconds = ((timings or {}).get(key) or {}).get("seconds")
    if seconds is None:
        return ""
    ctx = pct_note(_context(message, timings)["context_pct"]) if message is not None else ""
    return f" [{seconds:.2f} s, {ctx}]" if ctx else f" [{seconds:.2f} s]"


def trace_steps(
    namespace: tuple[str, ...],
    update: dict[str, Any],
    names: dict[tuple[str, ...], str],
    timings: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Steps for one streamed update, without `n`: a "model" step per model reply, a "tool" step per tool result.

    Call it before trace_lines on the same update, with the same `names`.
    `timings` is the dict from agent.timing.collect_timings; each step takes its `started_at` and `seconds`.
    """
    steps: list[dict[str, Any]] = []
    for node, change in update.items():
        messages = change.get("messages") if isinstance(change, dict) else None
        if not isinstance(messages, list):
            continue
        for message in messages:
            if isinstance(message, AIMessage):
                agent = _agent_of(message, namespace, names)
                if message.tool_calls:
                    names[namespace] = agent
                steps.append({
                    "agent": agent,
                    "kind": "model",
                    "model": message.response_metadata.get("model_name"),
                    **_timing(timings, model_key(message.id)),
                    "tokens": _tokens(message),
                    **_context(message, timings),
                    "text": message.text[:MAX_STEP_CHARS],
                    "tool_calls": [{"name": call["name"], "args": call["args"]} for call in message.tool_calls],
                })
                if message.invalid_tool_calls:
                    # Calls whose arguments couldn't be parsed; the agent loop doesn't run them.
                    steps[-1]["invalid_tool_calls"] = [
                        {"name": call.get("name"), "error": call.get("error"), "args": str(call.get("args") or "")[:MAX_STEP_CHARS]}
                        for call in message.invalid_tool_calls
                    ]
            elif isinstance(message, ToolMessage) and node == "tools":
                steps.append({
                    "agent": names.get(namespace, "main"),
                    "kind": "tool",
                    "tool": message.name,
                    "status": _tool_status(message),
                    **_timing(timings, tool_key(message.tool_call_id)),
                    "output": message.text[:MAX_STEP_CHARS],
                })
                if message.name == "grep" and message.status != "error":
                    # From the whole text, as `output` is cut at MAX_STEP_CHARS.
                    steps[-1]["files"] = grep_files(message.text)
                if verdicts := guard_verdicts(timings, message.tool_call_id):
                    steps[-1]["guard"] = verdicts
    return steps


def trace_lines(
    namespace: tuple[str, ...],
    update: dict[str, Any],
    names: dict[tuple[str, ...], str],
    timings: dict[str, dict[str, Any]] | None = None,
) -> list[str]:
    """Lines for one streamed update. `names` remembers which agent runs in each namespace.

    With `timings`, a call line ends with the model call's seconds and context use, such as " [1.23 s, ctx 14%]",
    and a result line with the tool run's seconds.
    """
    lines = []
    for node, change in update.items():
        messages = change.get("messages") if isinstance(change, dict) else None
        if not isinstance(messages, list):
            continue
        for message in messages:
            if isinstance(message, AIMessage) and message.invalid_tool_calls:
                agent = _agent_of(message, namespace, names)
                for call in message.invalid_tool_calls:
                    lines.append(f"[{agent}] UNREADABLE CALL {call.get('name')}: {_short(str(call.get('error') or ''))}")
            if isinstance(message, AIMessage) and message.tool_calls:
                agent = _agent_of(message, namespace, names)
                names[namespace] = agent
                # The model call's time goes on its first call line only; parallel calls share one model call.
                took = _seconds_note(timings, model_key(message.id), message)
                for call in message.tool_calls:
                    lines.append(f"[{agent}] calls {call['name']} {_short(json.dumps(call['args'], ensure_ascii=False))}{took}")
                    took = ""
            elif isinstance(message, AIMessage) and (took := _seconds_note(timings, model_key(message.id), message)):
                # A reply with no tool call: an agent's answer, or a subagent's text in place of its response tool.
                # Only a timed trace shows it, as it has nothing else to report.
                agent = _agent_of(message, namespace, names)
                lines.append(f"[{agent}] replies with {len(message.text)} chars{took}")
            elif isinstance(message, ToolMessage) and node == "tools":
                agent = names.get(namespace, "main")
                text = message.text
                took = _seconds_note(timings, tool_key(message.tool_call_id))
                if message.status == "error" and "permission denied" in text:
                    lines.append(f"[{agent}] DENIED {message.name}: {_short(text)}{took}")
                elif message.status == "error":
                    lines.append(f"[{agent}] ERROR {message.name}: {_short(text)}{took}")
                else:
                    lines.append(f"[{agent}] {message.name} returned {len(text)} chars: {_short(text)}{took}")
                lines += [guard_line(agent, message.name, v) for v in guard_verdicts(timings, message.tool_call_id)]
    return lines


# Answers one approval request (a ToolApprovalRequest dict from agent/gate.py) with
# {"type": "approve"} or {"type": "reject", "message": "..."}.
Approver = Callable[[dict[str, Any]], dict[str, Any]]


def run_turn(
    agent: Any,
    text: str,
    *,
    context: Any,
    config: dict[str, Any],
    trace: Callable[[str], None] | None = None,
    steps: Callable[[dict[str, Any]], None] | None = None,
    approve: Approver | None = None,
) -> dict[str, Any]:
    """Send one student message and return the final state, as `agent.invoke` would.

    With `trace`, call it with one line per tool call and per tool result, in order.
    With `steps`, call it with one step per model reply and per tool result, in order, numbered `n` from 1.
    With either, each model call and tool run is timed (agent/timing.py), and the times go into the steps and lines.
    When the tool gate pauses the turn for approval, `approve` answers each request and the turn goes on;
    without `approve`, the paused state comes back with its requests under "__interrupt__".
    """
    if trace is None and steps is None:
        return _stream_turn(agent, text, context=context, config=config, trace=None, steps=None, timings=None,
                            approve=approve)
    with collect_timings() as timings:
        return _stream_turn(agent, text, context=context, config=config, trace=trace, steps=steps, timings=timings,
                            approve=approve)


def _stream_turn(
    agent: Any,
    text: str,
    *,
    context: Any,
    config: dict[str, Any],
    trace: Callable[[str], None] | None,
    steps: Callable[[dict[str, Any]], None] | None,
    timings: dict[str, dict[str, Any]] | None,
    approve: Approver | None = None,
) -> dict[str, Any]:
    from langgraph.types import Command

    final: dict[str, Any] = {}
    names: dict[tuple[str, ...], str] = {}
    seen: set[str] = set()
    count = 0
    payload: Any = {"messages": [{"role": "user", "content": text}]}
    while True:
        pending: dict[str, Any] = {}
        for namespace, mode, chunk in agent.stream(
            payload,
            context=context,
            config=config,
            stream_mode=["updates", "values"],
            subgraphs=True,
        ):
            if mode == "values":
                if namespace == ():
                    final = chunk
            elif isinstance(chunk, dict):
                for request in chunk.get("__interrupt__", ()):
                    pending[request.id] = request
                chunk = only_new_messages(chunk, seen)
                if steps is not None:
                    for step in trace_steps(namespace, chunk, names, timings):
                        count += 1
                        steps({"n": count, **step})
                if trace is not None:
                    for line in trace_lines(namespace, chunk, names, timings):
                        trace(line)
        if not pending:
            return final
        if approve is None:
            return {**final, "__interrupt__": list(pending.values())}
        answers = {}
        for request_id, request in pending.items():
            answers[request_id] = approve(request.value)
            if trace is not None:
                trace(f"[approval] {request.value.get('name')} {json.dumps(request.value.get('args'))[:MAX_TRACE_CHARS]}"
                      f" -> {answers[request_id].get('type')}")
        payload = Command(resume=answers)
