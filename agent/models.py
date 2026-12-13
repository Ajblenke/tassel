"""Where each agent's model calls go: straight to OpenAI, or through OpenRouter, and how a failed call is retried.

A model name is LangChain's "provider:model". "openai:gpt-5.6-luna" goes straight to OpenAI with OPENAI_API_KEY,
as before. "openrouter:openai/gpt-5.6-luna" goes through OpenRouter's OpenAI-compatible endpoint instead, with
the key in OPENROUTER_API_KEY, or GUARD_API_KEY (the request check's OpenRouter key) when that one is not set.

MODEL_GATEWAY=openrouter in .env moves every "openai:<name>" agent model (AGENT_MODEL, READER_MODEL,
RESEARCHER_MODEL, ARTIST_MODEL and JUDGE_MODEL) to OpenRouter as "openai/<name>", so one line moves them all,
off the OpenAI account's per-minute limit. A key is read from the environment only; it is never printed or logged.

OpenRouter calls use Chat Completions (not the Responses API that deepagents picks for OpenAI) and ask OpenRouter
for usage accounting, so each reply carries its cost in US dollars; `agent.usage.count_tokens` keeps it.

`model_retry()` is the middleware every agent gets: a call that fails with a rate limit (429), a timeout, a
server error (5xx) or an empty or cut-off reply waits and tries again, so one of them doesn't end a scenario.
"""

import os
import sys
from typing import Any

from langchain.agents.middleware import ModelRetryMiddleware
from langchain_core.language_models import BaseChatModel

OPENROUTER_URL = "https://openrouter.ai/api/v1"
GATEWAYS = ("", "openai", "openrouter")

# Retries: waits of about 2, 4, 8, 16, 32 and 60 seconds (with jitter), so a rate limit counted per minute clears.
RETRIES = 6
FIRST_WAIT = 2.0
MAX_WAIT = 60.0
# Errors that come with no status code but are worth another try, by their message.
TRANSIENT_MESSAGES = (
    "stream ended before a terminal response event",
    "empty response",
    "null value for 'choices'",
    "missing 'choices'",
)


def gateway() -> str:
    """MODEL_GATEWAY: "" or "openai" (each model as named) or "openrouter"."""
    value = os.environ.get("MODEL_GATEWAY", "").strip().lower()
    if value not in GATEWAYS:
        raise ValueError(f"MODEL_GATEWAY={value!r}: use openrouter, or leave it unset.")
    return value


def routed_name(name: str) -> str:
    """The model name after MODEL_GATEWAY: with openrouter, "openai:x" becomes "openrouter:openai/x"."""
    if gateway() == "openrouter" and name.startswith("openai:"):
        return "openrouter:openai/" + name.split(":", 1)[1]
    return name


def openrouter_key() -> str | None:
    return os.environ.get("OPENROUTER_API_KEY") or os.environ.get("GUARD_API_KEY") or None


def make_model(model: str | BaseChatModel, **kwargs: Any) -> str | BaseChatModel:
    """A model for `create_deep_agent` or a subagent spec.

    A "provider:model" string that stays with its own provider is returned as it is, so deepagents resolves it
    the way it always has. An OpenRouter model comes back as a ChatOpenAI pointed at OpenRouter.
    """
    if not isinstance(model, str):
        return model
    name = routed_name(model)
    if not name.startswith("openrouter:"):
        return name
    from langchain_openai import ChatOpenAI

    key = openrouter_key()
    if not key:
        raise RuntimeError(f"{name} needs an OpenRouter key: set OPENROUTER_API_KEY (or GUARD_API_KEY) in your .env.")
    return ChatOpenAI(
        model=name.split(":", 1)[1],
        base_url=os.environ.get("OPENROUTER_BASE_URL", OPENROUTER_URL),
        api_key=key,
        use_responses_api=False,
        stream_usage=True,
        max_retries=2,  # the client's own retries; model_retry() waits longer on top of them
        extra_body={"usage": {"include": True}},
        **kwargs,
    )


def retryable(error: BaseException) -> bool:
    """Whether a failed model call is worth another try: rate limits, timeouts, server errors, empty replies.

    Not a bad request, a wrong key or an empty OpenRouter balance (400, 401, 402, 403, 404): those fail at once.
    """
    import openai

    if isinstance(error, (openai.APIConnectionError, openai.RateLimitError, openai.InternalServerError)):
        ok = True
    elif isinstance(error, openai.APIStatusError):
        ok = error.status_code in (408, 409, 429) or error.status_code >= 500
    else:
        text = str(error).lower()
        ok = any(m in text for m in TRANSIENT_MESSAGES)
    if ok:
        print(f"[retry] model call failed ({type(error).__name__}); waiting to try again", file=sys.stderr)
    return ok


def model_retry() -> ModelRetryMiddleware:
    """Retry a failed model call with exponential backoff; after the last try the error ends the turn as before."""
    return ModelRetryMiddleware(max_retries=RETRIES, retry_on=retryable, on_failure="error",
                                backoff_factor=2.0, initial_delay=FIRST_WAIT, max_delay=MAX_WAIT)
