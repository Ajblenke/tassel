"""The model retry wired into the real agents (agent/main.py), with the scripted fake model: no API key, no cost.

tests/test_models.py checks which errors are retried on a bare agent; these check that `build_main_agent`
gives the retry to the main agent and to each subagent, and that a retry adds nothing to the thread.
"""

from typing import Any

import httpx
import openai
import pytest
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import Field

from agent import models
from agent.researcher import build_researcher
from tests.fakes import ScriptedChatModel
from tests.helpers import SEMESTER, delegate, run

# Its text matches TRANSIENT_MESSAGES in agent/models.py, as the Responses API stream error does.
STREAM_ENDED = ValueError("ResponseError(code='server_error', message='Stream ended before a terminal response event')")


def status_error(cls: type, code: int) -> Exception:
    response = httpx.Response(code, request=httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions"))
    return cls(f"Error code: {code}", response=response, body=None)


class FailsFirst(ScriptedChatModel):
    """Raises the scripted errors on its first calls, then answers."""

    errors: list[Any] = Field(default_factory=list)

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if self.errors:
            self.calls.append(list(messages))
            raise self.errors.pop(0)
        return super()._generate(messages, stop, run_manager, **kwargs)


@pytest.fixture(autouse=True)
def no_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(models, "FIRST_WAIT", 0.0)


def test_a_rate_limit_then_a_dropped_stream_still_answer_the_turn(sandbox):
    model = FailsFirst(errors=[status_error(openai.RateLimitError, 429), STREAM_ENDED],
                       replies=[AIMessage(content="Hello.")])
    state = run(sandbox, model, [])
    assert state["messages"][-1].text == "Hello."
    assert len(model.calls) == 3
    # The retry sends the same request again: no duplicate student message reaches the thread.
    assert [m.text for m in state["messages"] if isinstance(m, HumanMessage)] == ["help me study"]


def test_a_subagent_call_is_retried_too(sandbox):
    main = ScriptedChatModel(replies=[delegate("researcher", "find a source on RAG"), AIMessage(content="Done.")])
    researcher = FailsFirst(errors=[status_error(openai.RateLimitError, 429)],
                            replies=[AIMessage(content="One source.")])
    state = run(sandbox, main, [build_researcher(SEMESTER, lambda query: [], model=researcher)])
    assert state["messages"][-1].text == "Done."
    assert len(researcher.calls) == 2
