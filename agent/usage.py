"""Count the tokens of every model call in a turn, keep them in the SQLite file, and check a token limit.

Tokens are one dimension of the evaluation (cost), so every turn is recorded, not only those near a limit.
The count covers the main agent and its subagents: LangChain's usage callback sees every model call
made inside `count_tokens()`, and keys the totals by model name.
Cached input tokens and reasoning tokens are kept apart too, because they are priced differently.
A provider that reports each reply's cost, as OpenRouter does (agent/models.py), adds `reported_cost_usd` and
`calls_with_cost` beside `calls` for that model, and `agent.gold.cost_usd` uses that cost over the price table.

A student who brings their own API key sets their own limit (`--token-limit`), counted per day.
The app warns at WARN_AT of the limit and refuses a new turn once the limit is reached.
"""

import sqlite3
from collections.abc import Iterator
from contextvars import ContextVar
from contextlib import closing, contextmanager
from datetime import date, datetime
from pathlib import Path

from typing import Any

from langchain_core.callbacks import UsageMetadataCallbackHandler
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, LLMResult
from langchain_core.tracers.context import register_configure_hook

WARN_AT = 0.8
KEYS = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_tokens", "total_tokens")

# One hook for the whole program. LangChain's get_usage_metadata_callback() registers a new global hook
# on every call and never removes it, so a long chat or gold run would pile them up.
_handler: ContextVar[UsageMetadataCallbackHandler | None] = ContextVar("data305_token_usage", default=None)
register_configure_hook(_handler, inheritable=True)

SCHEMA = """
CREATE TABLE IF NOT EXISTS token_usage (
  id INTEGER PRIMARY KEY,
  student_id TEXT NOT NULL,
  semester TEXT NOT NULL,
  class_id TEXT NOT NULL,
  model TEXT NOT NULL,
  input_tokens INTEGER NOT NULL,
  cached_input_tokens INTEGER NOT NULL,
  output_tokens INTEGER NOT NULL,
  reasoning_tokens INTEGER NOT NULL,
  total_tokens INTEGER NOT NULL,
  at TEXT NOT NULL
)
"""

Usage = dict[str, dict[str, Any]]


def reported_cost(response: LLMResult) -> float | None:
    """The cost the provider reported for one reply, in US dollars (OpenRouter's usage.cost), or None."""
    usages = [(response.llm_output or {}).get("token_usage")]
    try:
        generation = response.generations[0][0]
    except IndexError:
        generation = None
    if isinstance(generation, ChatGeneration) and isinstance(generation.message, AIMessage):
        usages.append(generation.message.response_metadata.get("token_usage"))
    for usage in usages:
        if isinstance(usage, dict) and isinstance(usage.get("cost"), (int, float)):
            return float(usage["cost"])
    return None


class UsageAndCost(UsageMetadataCallbackHandler):
    """LangChain's token counts by model, plus the number of calls and any cost the provider reported."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: dict[str, dict[str, float]] = {}

    def on_llm_end(self, response: LLMResult, **kwargs: Any) -> None:
        super().on_llm_end(response, **kwargs)
        try:
            message = response.generations[0][0].message  # type: ignore[attr-defined]
        except (IndexError, AttributeError):
            return
        model = message.response_metadata.get("model_name") if isinstance(message, AIMessage) else None
        if not model or not message.usage_metadata:
            return  # the same calls the token counts skip
        cost = reported_cost(response)
        with self._lock:
            acc = self.calls.setdefault(model, {"calls": 0, "calls_with_cost": 0, "reported_cost_usd": 0.0})
            acc["calls"] += 1
            if cost is not None:
                acc["calls_with_cost"] += 1
                acc["reported_cost_usd"] += cost


@contextmanager
def count_tokens() -> Iterator[Usage]:
    """Inside the block, collect token counts by model name; the dict is filled in when the block ends.

    It is filled in even when the block raises, so a failed turn still counts the calls that finished.
    Each value has the KEYS: cached_input_tokens is part of input_tokens, reasoning_tokens part of output_tokens.
    When the provider reported a cost for any call, the value also has calls, calls_with_cost and reported_cost_usd.
    """
    callback = UsageAndCost()
    token = _handler.set(callback)
    totals: Usage = {}
    try:
        yield totals
    finally:
        _handler.reset(token)
        for model, usage in callback.usage_metadata.items():
            totals[model] = {
                "input_tokens": int(usage.get("input_tokens", 0)),
                "cached_input_tokens": int((usage.get("input_token_details") or {}).get("cache_read", 0)),
                "output_tokens": int(usage.get("output_tokens", 0)),
                "reasoning_tokens": int((usage.get("output_token_details") or {}).get("reasoning", 0)),
                "total_tokens": int(usage.get("total_tokens", 0)),
            }
            calls = callback.calls.get(model)
            if calls and calls["calls_with_cost"]:
                totals[model].update(calls=int(calls["calls"]), calls_with_cost=int(calls["calls_with_cost"]),
                                     reported_cost_usd=calls["reported_cost_usd"])


def summed(usage: Usage) -> dict[str, int]:
    """All models together."""
    return {k: sum(u[k] for u in usage.values()) for k in KEYS}


def _connect(db: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db), timeout=30)
    conn.execute(SCHEMA)
    return conn


def record_usage(db: Path, usage: Usage, *, student_id: str, semester: str, class_id: str,
                 at: datetime | None = None) -> None:
    """Add one row per model for a turn."""
    stamp = (at or datetime.now()).isoformat(timespec="seconds")
    with closing(_connect(db)) as conn, conn:
        conn.executemany(
            f"INSERT INTO token_usage (student_id, semester, class_id, model, {', '.join(KEYS)}, at)"
            f" VALUES (?, ?, ?, ?, {', '.join('?' * len(KEYS))}, ?)",
            [(student_id, semester, class_id, model, *(u[k] for k in KEYS), stamp) for model, u in usage.items()],
        )


def tokens_on(db: Path, student_id: str, day: date) -> int:
    """A student's total tokens on one day, over every class."""
    with closing(_connect(db)) as conn:
        (total,) = conn.execute(
            "SELECT COALESCE(SUM(total_tokens), 0) FROM token_usage WHERE student_id = ? AND substr(at, 1, 10) = ?",
            (student_id, day.isoformat()),
        ).fetchone()
    return total


def limit_message(used: int, limit: int | None) -> tuple[bool, str | None]:
    """Whether a new turn may run, and what to tell the student first, for a daily token limit."""
    if limit is None:
        return True, None
    if used >= limit:
        return False, (f"You have used {used:,} of your {limit:,} tokens for today. "
                       "Raise --token-limit to go on, or come back tomorrow.")
    if used >= WARN_AT * limit:
        return True, f"Note: you have used {used:,} of your {limit:,} tokens for today."
    return True, None
