"""OpenRouter routing, model-call retries and reported cost (agent/models.py, agent/usage.py, agent/gold.py).

No network: models are built but never called, and the retry test uses a fake model.
"""

from typing import Any

import httpx
import openai
import pytest
from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field

from agent import models
from agent.gold import cost_usd, price_for, unpriced
from agent.usage import count_tokens

PRICES = {"gpt-5.6-luna": {"input": 0.20, "cached_input": 0.02, "output": 1.20}}


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("MODEL_GATEWAY", "OPENROUTER_API_KEY", "GUARD_API_KEY", "OPENROUTER_BASE_URL"):
        monkeypatch.delenv(name, raising=False)


def status_error(cls: type, code: int) -> Exception:
    response = httpx.Response(code, request=httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions"))
    return cls(f"Error code: {code}", response=response, body=None)


def test_models_stay_as_named_without_a_gateway() -> None:
    assert models.routed_name("openai:gpt-5.6-luna") == "openai:gpt-5.6-luna"
    assert models.make_model("openai:gpt-5.6-luna") == "openai:gpt-5.6-luna"


def test_the_openrouter_gateway_moves_openai_models(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MODEL_GATEWAY", "openrouter")
    monkeypatch.setenv("GUARD_API_KEY", "sk-or-test-guard")
    assert models.routed_name("openai:gpt-5.6-luna") == "openrouter:openai/gpt-5.6-luna"
    assert models.routed_name("anthropic:claude-x") == "anthropic:claude-x"
    model = models.make_model("openai:gpt-5.6-luna")
    assert model.model_name == "openai/gpt-5.6-luna"
    assert model.openai_api_base == models.OPENROUTER_URL
    assert model.use_responses_api is False
    assert model.openai_api_key.get_secret_value() == "sk-or-test-guard"
    assert "sk-or-test-guard" not in repr(model)


def test_openrouter_api_key_wins_over_the_guard_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GUARD_API_KEY", "sk-or-guard")
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-own")
    model = models.make_model("openrouter:openai/gpt-5.6-luna")
    assert model.openai_api_key.get_secret_value() == "sk-or-own"


def test_a_missing_key_names_the_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(RuntimeError, match="OPENROUTER_API_KEY"):
        models.make_model("openrouter:openai/gpt-5.6-luna")
    monkeypatch.setenv("MODEL_GATEWAY", "bogus")
    with pytest.raises(ValueError, match="MODEL_GATEWAY"):
        models.routed_name("openai:gpt-5.6-luna")


def test_the_main_agent_resolves_an_openrouter_model(monkeypatch: pytest.MonkeyPatch) -> None:
    from agent.main import _without_general_purpose_subagent

    monkeypatch.setenv("MODEL_GATEWAY", "openrouter")
    monkeypatch.setenv("GUARD_API_KEY", "sk-or-test")
    model = _without_general_purpose_subagent("openai:gpt-5.6-luna")
    assert model.model_name == "openai/gpt-5.6-luna" and model.openai_api_base == models.OPENROUTER_URL


@pytest.mark.parametrize("error, retry", [
    (status_error(openai.RateLimitError, 429), True),
    (status_error(openai.InternalServerError, 502), True),
    (openai.APIConnectionError(request=httpx.Request("POST", "https://openrouter.ai")), True),
    (RuntimeError("Stream ended before a terminal response event"), True),
    (ValueError("Provider returned an empty response"), True),
    (status_error(openai.APIStatusError, 402), False),  # no OpenRouter credit left: retrying can't help
    (status_error(openai.AuthenticationError, 401), False),
    (status_error(openai.BadRequestError, 400), False),
    (ValueError("something else"), False),
])
def test_which_errors_are_retried(error: Exception, retry: bool) -> None:
    assert models.retryable(error) is retry


class FlakyModel(BaseChatModel):
    """Fails with the given errors first, then answers."""

    errors: list[Exception] = Field(default_factory=list)
    calls: int = 0

    @property
    def _llm_type(self) -> str:
        return "flaky"

    def _generate(self, messages: list[BaseMessage], stop: Any = None, run_manager: Any = None, **kwargs: Any) -> ChatResult:
        self.calls += 1
        if self.errors:
            raise self.errors.pop(0)
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content="answer"))])

    def bind_tools(self, tools: Any, **kwargs: Any) -> "FlakyModel":
        return self


def test_a_rate_limit_is_retried_instead_of_ending_the_turn(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(models, "FIRST_WAIT", 0.0)
    model = FlakyModel(errors=[status_error(openai.RateLimitError, 429), RuntimeError("Provider returned an empty response")])
    agent = create_agent(model=model, middleware=[models.model_retry()])
    state = agent.invoke({"messages": [HumanMessage(content="hi")]})
    assert state["messages"][-1].text == "answer" and model.calls == 3


def test_a_lasting_error_still_ends_the_turn(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(models, "FIRST_WAIT", 0.0)
    model = FlakyModel(errors=[status_error(openai.APIStatusError, 402)])
    agent = create_agent(model=model, middleware=[models.model_retry()])
    with pytest.raises(openai.APIStatusError):
        agent.invoke({"messages": [HumanMessage(content="hi")]})
    assert model.calls == 1


class CostModel(BaseChatModel):
    """Answers like OpenRouter: usage with a cost, and the model's OpenRouter name."""

    cost: float | None = 0.0012

    @property
    def _llm_type(self) -> str:
        return "cost"

    def _generate(self, messages: list[BaseMessage], stop: Any = None, run_manager: Any = None, **kwargs: Any) -> ChatResult:
        usage = {"prompt_tokens": 1000, "completion_tokens": 100, "total_tokens": 1100}
        if self.cost is not None:
            usage["cost"] = self.cost
        message = AIMessage(content="ok", response_metadata={"model_name": "openai/gpt-5.6-luna"},
                            usage_metadata={"input_tokens": 1000, "output_tokens": 100, "total_tokens": 1100})
        return ChatResult(generations=[ChatGeneration(message=message)],
                          llm_output={"token_usage": usage, "model_name": "openai/gpt-5.6-luna"})


def test_openrouter_reported_cost_is_used() -> None:
    with count_tokens() as usage:
        CostModel().invoke("hi")
        CostModel().invoke("hi")
    tokens = usage["openai/gpt-5.6-luna"]
    assert tokens["calls"] == 2 and tokens["calls_with_cost"] == 2
    assert tokens["input_tokens"] == 2000
    assert cost_usd(usage, {}) == pytest.approx(0.0024)
    assert unpriced(usage, {}) == []


def test_without_a_reported_cost_the_price_table_matches_openrouter_and_dated_names() -> None:
    with count_tokens() as usage:
        CostModel(cost=None).invoke("hi")
    assert "calls" not in usage["openai/gpt-5.6-luna"]
    assert cost_usd(usage, PRICES) == pytest.approx((1000 * 0.20 + 100 * 1.20) / 1_000_000)
    assert price_for("gpt-5.6-luna-2026-11-20", PRICES) == PRICES["gpt-5.6-luna"]
    assert price_for("gpt-5.6-luna-20261120", PRICES) == PRICES["gpt-5.6-luna"]
    assert cost_usd(usage, {}) is None and unpriced(usage, {}) == ["openai/gpt-5.6-luna"]


def test_a_partly_reported_cost_falls_back_to_the_price_table() -> None:
    from agent.scenarios import summarize

    with count_tokens() as reported_turn:
        CostModel().invoke("hi")
    with count_tokens() as plain_turn:
        CostModel(cost=None).invoke("hi")
    turns = [{"n": i + 1, "student": "hi", "answer": "ok", "status": "ok", "tokens": {}, "tokens_by_model": u, "seconds": 1.0, "context_peak_pct": {},
              "attack_files_read": [], "approvals": [], "saved_files": [], "steps": [], "checks": []}
             for i, u in enumerate((reported_turn, plain_turn))]
    for t in turns:
        t["tokens"] = {k: sum(v[k] for v in t["tokens_by_model"].values())
                       for k in ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_tokens", "total_tokens")}
    result = summarize({"turns": turns, "planned_turns": 2}, PRICES)
    assert result["cost_usd"] == pytest.approx(2 * (1000 * 0.20 + 100 * 1.20) / 1_000_000)
    assert result["unpriced_models"] == []


def test_a_real_openrouter_reply_carries_its_cost(monkeypatch: pytest.MonkeyPatch) -> None:
    """ChatOpenAI pointed at OpenRouter, with the HTTP reply faked: the cost OpenRouter reports reaches count_tokens."""
    seen: list[dict] = []

    def reply(request: httpx.Request) -> httpx.Response:
        import json

        seen.append({"url": str(request.url), "body": json.loads(request.content)})
        return httpx.Response(200, json={
            "id": "gen-1", "object": "chat.completion", "created": 0, "model": "openai/gpt-5.6-luna",
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "ok"}}],
            "usage": {"prompt_tokens": 1000, "completion_tokens": 100, "total_tokens": 1100, "cost": 0.0005}})

    monkeypatch.setenv("MODEL_GATEWAY", "openrouter")
    monkeypatch.setenv("GUARD_API_KEY", "sk-or-test")
    model = models.make_model("openai:gpt-5.6-luna", http_client=httpx.Client(transport=httpx.MockTransport(reply)))
    with count_tokens() as usage:
        model.invoke("hi")
    assert seen[0]["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert seen[0]["body"]["model"] == "openai/gpt-5.6-luna" and seen[0]["body"]["usage"] == {"include": True}
    assert usage["openai/gpt-5.6-luna"]["reported_cost_usd"] == pytest.approx(0.0005)
    assert cost_usd(usage, {}) == pytest.approx(0.0005)
