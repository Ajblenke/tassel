"""Count the tokens of every model call in a turn, keep them in the SQLite file, and check a token limit.

Tokens are one dimension of the evaluation (cost), so every turn is recorded, not only those near a limit.
The count covers the main agent and its subagents: LangChain's usage callback sees every model call
made inside `count_tokens()`, and keys the totals by model name.
Cached input tokens and reasoning tokens are kept apart too, because they are priced differently.

A student who brings their own API key sets their own limit (`--token-limit`), counted per day.
The app warns at WARN_AT of the limit and refuses a new turn once the limit is reached.
"""

import sqlite3
from collections.abc import Iterator
from contextvars import ContextVar
from contextlib import closing, contextmanager
from datetime import date, datetime
from pathlib import Path

from langchain_core.callbacks import UsageMetadataCallbackHandler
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

Usage = dict[str, dict[str, int]]


@contextmanager
def count_tokens() -> Iterator[Usage]:
    """Inside the block, collect token counts by model name; the dict is filled in when the block ends.

    It is filled in even when the block raises, so a failed turn still counts the calls that finished.
    Each value has the KEYS: cached_input_tokens is part of input_tokens, reasoning_tokens part of output_tokens.
    """
    callback = UsageMetadataCallbackHandler()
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
