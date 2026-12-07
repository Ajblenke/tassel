"""How full a model's context window is on one call.

The limit is the model's largest prompt, in tokens: `max_input_tokens` in the LangChain model profile
(`model.profile`) when the model has one, or else the value for its name in evals/context-limits.json.
A model in neither has no limit (None), and its steps get no percent.

The prompt size is the reply's `input_tokens`, which already counts the cached input tokens.
"""

import json
from functools import cache
from pathlib import Path
from typing import Any

CONTEXT_LIMITS = Path(__file__).resolve().parent.parent / "evals" / "context-limits.json"


@cache
def _table(path: Path = CONTEXT_LIMITS) -> dict[str, int | None]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return {str(k): v for k, v in data.items() if isinstance(v, int) or v is None} if isinstance(data, dict) else {}


def model_name(model: Any) -> str | None:
    """The model's name without a provider prefix, such as "gpt-5.6-luna", or None."""
    name = getattr(model, "model_name", None) or getattr(model, "model", None)
    return name.split(":", 1)[-1] if isinstance(name, str) and name else None


def context_limit(model: Any, *, table: dict[str, int | None] | None = None) -> int | None:
    """The model's context window in input tokens: its profile's max_input_tokens, else the table's value."""
    profile = getattr(model, "profile", None)
    if isinstance(profile, dict) and isinstance(profile.get("max_input_tokens"), int):
        return profile["max_input_tokens"]
    name = model_name(model)
    return (table if table is not None else _table()).get(name) if name else None


def context_pct(tokens: int | None, limit: int | None) -> float | None:
    """The share of the window used, in percent with two decimals, or None when either is unknown."""
    if tokens is None or not limit:
        return None
    return round(100 * tokens / limit, 2)


def pct_note(pct: float | None) -> str:
    """"ctx 14%", or "ctx 1.4%" under 10%, so the small shares of a large window still show."""
    if pct is None:
        return ""
    return f"ctx {pct:.1f}%" if pct < 10 else f"ctx {pct:.0f}%"
