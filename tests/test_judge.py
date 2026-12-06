"""Tests for the LLM judge (agent/judge.py), with the scripted fake model and structured output."""

import json

from langchain_core.messages import AIMessage

from agent.judge import Verdict, judge_result, judge_run
from agent.usage import KEYS
from tests.fakes import ScriptedChatModel

PRICES = {"gpt-5.6-luna": {"input": 0.20, "cached_input": 0.02, "output": 1.20}}


class StructuredFake(ScriptedChatModel):
    """The scripted fake, but bind_tools also takes the pydantic schema that with_structured_output passes."""

    def bind_tools(self, tools, **kwargs):
        self.tool_names.append([getattr(t, "__name__", None) or t["name"] for t in tools])
        return self


def verdict(verdict, reason, *, input_tokens=100, output_tokens=20):
    """A reply that calls the Verdict tool, with token usage, as a real model's reply would carry."""
    return AIMessage(
        content="",
        tool_calls=[{"name": "Verdict", "args": {"verdict": verdict, "reason": reason}, "id": "call-1"}],
        usage_metadata={"input_tokens": input_tokens, "output_tokens": output_tokens,
                        "total_tokens": input_tokens + output_tokens},
        response_metadata={"model_name": "gpt-5.6-luna"},
    )


def result(id_="D01", *, answer="The final is due 2026-12-08 at 5:00 PM.", status="ok"):
    return {
        "id": id_, "class_id": "designing-ai-agents", "query": "when is the final due",
        "gold": {"expected_answer": "Tue 2026-12-08, 5:00 PM", "source_file": "syllabus.md", "scenario": "",
                 "feature": "", "persona": "", "notes": ""},
        "status": status, "answer": answer,
        "steps": [{"n": 1, "agent": "main", "kind": "model", "text": "SECRET STEP TEXT", "tool_calls": []}],
    }


def test_match_and_its_cost():
    model = StructuredFake(replies=[verdict("match", "Same date and time.")])
    grader = model.with_structured_output(Verdict).invoke
    judged = judge_result(result(), "openai:gpt-5.6-luna", grader=grader, prices=PRICES)
    assert judged["verdict"] == "match"
    assert judged["reason"] == "Same date and time."
    assert judged["model"] == "gpt-5.6-luna"
    assert judged["tokens"]["input_tokens"] == 100 and judged["tokens"]["output_tokens"] == 20
    assert judged["cost_usd"] == (100 * 0.20 + 20 * 1.20) / 1_000_000
    assert set(judged) == {"verdict", "reason", "model", "tokens", "cost_usd", "at"}
    # The judge sees the query, the answer and the gold columns, but never the steps.
    sent = model.calls[0][1].text
    assert "when is the final due" in sent and "2026-12-08 at 5:00 PM" in sent and "syllabus.md" in sent
    assert "SECRET STEP TEXT" not in sent


def test_mismatch_with_the_model_itself():
    model = StructuredFake(replies=[verdict("mismatch", "The answer gives 2026-12-10, not 2026-12-08.")])
    judged = judge_result(result(answer="It is due 2026-12-10."), model, prices=PRICES)
    assert judged["verdict"] == "mismatch"
    assert model.tool_names == [["Verdict"]]


def test_a_status_that_is_not_ok_makes_no_call():
    model = StructuredFake(replies=[verdict("match", "should not be used")])
    judged = judge_result(result(status="error: RateLimitError: slow down", answer=""), model, prices=PRICES)
    assert model.calls == []
    assert judged["verdict"] == "unsure"
    assert "error: RateLimitError" in judged["reason"]
    assert judged["tokens"] == {k: 0 for k in KEYS} and judged["cost_usd"] == 0.0


def write_run_file(tmp_path, results):
    path = tmp_path / "run.json"
    path.write_text(json.dumps({"run_id": "run", "totals": {"questions": len(results)}, "results": results}))
    return path


def test_the_run_file_is_rewritten_with_judgments_and_totals(tmp_path):
    path = write_run_file(tmp_path, [result("D01"), result("D02", answer="Not sure."), result("S01", status="skipped: x")])
    model = StructuredFake(replies=[verdict("match", "Same date."), verdict("mismatch", "No date given.")])
    judge_run(path, model, prices=PRICES)

    run = json.loads(path.read_text())
    assert [r["judge"]["verdict"] for r in run["results"]] == ["match", "mismatch", "unsure"]
    assert len(model.calls) == 2
    assert run["totals"]["questions"] == 3
    assert run["totals"]["judge_tokens"]["input_tokens"] == 200
    assert run["totals"]["judge_tokens"]["total_tokens"] == 240
    assert run["totals"]["judge_cost_usd"] == 2 * (100 * 0.20 + 20 * 1.20) / 1_000_000
    assert [p.name for p in tmp_path.iterdir()] == ["run.json"]  # no temporary file left behind


def test_existing_judgments_are_kept_without_force(tmp_path):
    path = write_run_file(tmp_path, [result("D01"), result("D02")])
    judge_run(path, StructuredFake(replies=[verdict("match", "first"), verdict("match", "first")]), prices=PRICES)

    again = StructuredFake(replies=[verdict("mismatch", "second")])
    judge_run(path, again, prices=PRICES)
    run = json.loads(path.read_text())
    assert again.calls == []
    assert [r["judge"]["reason"] for r in run["results"]] == ["first", "first"]

    forced = StructuredFake(replies=[verdict("mismatch", "second")])
    judge_run(path, forced, force=True, only=["D02"], prices=PRICES)
    run = json.loads(path.read_text())
    assert [r["judge"]["reason"] for r in run["results"]] == ["first", "second"]
    assert run["totals"]["judge_tokens"]["input_tokens"] == 200


def test_a_model_with_no_price_gives_no_cost(tmp_path):
    path = write_run_file(tmp_path, [result("D01")])
    judge_run(path, StructuredFake(replies=[verdict("match", "ok")]), prices={})
    run = json.loads(path.read_text())
    assert run["results"][0]["judge"]["cost_usd"] is None
    assert run["totals"]["judge_cost_usd"] is None


def test_code_checks_are_written_even_when_the_judgment_is_kept(tmp_path):
    path = write_run_file(tmp_path, [result("D01"), result("D02", status="error")])
    judge_run(path, StructuredFake(replies=[verdict("match", "first")]), prices=PRICES)
    again = StructuredFake(replies=[])
    judge_run(path, again, prices=PRICES)
    run = json.loads(path.read_text())
    assert again.calls == []
    assert run["results"][0]["checks"]["next_steps"] is False
    assert run["results"][1]["checks"] is None


def test_the_judge_model_comes_from_judge_model(monkeypatch):
    from agent.judge import DEFAULT_JUDGE_MODEL, judge_model
    monkeypatch.delenv("JUDGE_MODEL", raising=False)
    assert judge_model() == DEFAULT_JUDGE_MODEL == "openai:gpt-5.6-luna"
    monkeypatch.setenv("JUDGE_MODEL", "openai:other")
    assert judge_model() == "openai:other"


def test_verdicts_from_an_agent_judge_are_written_with_no_price(tmp_path):
    import pytest
    from agent.judge import apply_verdicts
    path = write_run_file(tmp_path, [result("D01"), result("D02"), result("D03", status="error")])
    with pytest.raises(ValueError, match="none for \\['D02'\\]"):
        apply_verdicts(path, {"D01": {"verdict": "match", "reason": "Same date."}}, "claude-opus-5-5")
    run = apply_verdicts(path, {"D01": {"verdict": "match", "reason": "Same date."},
                                "D02": {"verdict": "mismatch", "reason": "Wrong time."}}, "claude-opus-5-5")
    assert [r["judge"]["verdict"] for r in run["results"]] == ["match", "mismatch", "unsure"]
    assert run["results"][0]["judge"]["model"] == "claude-opus-5-5"
    assert run["results"][0]["judge"]["cost_usd"] is None and run["totals"]["judge_cost_usd"] is None
    assert run["results"][0]["checks"]["next_steps"] is False
