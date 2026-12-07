"""Tests for the turn trace (agent/trace.py), with the scripted fake model."""

import re
import time
from datetime import datetime

from langchain_core.messages import AIMessage

from agent.context import Context
from agent.main import build_main_agent, thread_id_for
from agent.reader import READER_NAME, build_reader
from agent.trace import MAX_STEP_CHARS, MAX_TRACE_CHARS, run_turn
from tests.conftest import SEMESTER
from tests.fakes import ScriptedChatModel
from tests.helpers import delegate, tool_call

CLASS = "designing-ai-agents"
MATERIALS = f"/{SEMESTER}/{CLASS}/materials"


def turn(sandbox, main_replies, reader_replies, trace, steps=None):
    materials = sandbox / SEMESTER / CLASS / "materials"
    materials.mkdir(exist_ok=True)
    (materials / "hw3.md").write_text("HW3 covers ReAct. " * 30)
    reader = build_reader(sandbox, SEMESTER, model=ScriptedChatModel(replies=reader_replies))
    agent = build_main_agent(ScriptedChatModel(replies=main_replies), sandbox, SEMESTER, subagents=[reader])
    context = Context("s1", CLASS)
    config = {"configurable": {"thread_id": thread_id_for(context, SEMESTER)}}
    return run_turn(agent, "help with hw3", context=context, config=config, trace=trace, steps=steps)


MAIN = [
    tool_call("write_file", file_path=f"/{SEMESTER}/{CLASS}/AGENTS.md", content="casual"),
    delegate(READER_NAME, "What does hw3 cover?"),
]
READER = [
    tool_call("read_file", file_path=f"{MATERIALS}/hw3.md"),
    tool_call("read_file", file_path=f"/{SEMESTER}/linear-algebra/materials/x.md"),
    tool_call("MaterialExtracts", summary="HW3 covers ReAct.", extracts=[]),
]


def test_trace_shows_each_agent_call_and_gate_refusal_in_order(sandbox):
    lines = []
    turn(sandbox, list(MAIN), list(READER), lines.append)
    assert lines[0].startswith("[main] calls write_file")
    assert lines[1].startswith("[main] DENIED write_file: Error: permission denied: AGENTS.md")
    assert lines[2].startswith("[main] calls task") and '"subagent_type": "reader"' in lines[2]
    assert lines[3].startswith("[reader] calls read_file") and "hw3.md" in lines[3]
    assert lines[4].startswith("[reader] read_file returned")
    assert lines[5].startswith("[reader] calls read_file") and "linear-algebra" in lines[5]
    assert lines[6].startswith("[reader] DENIED read_file")
    # A subagent's final reply is a call to its response tool.
    assert lines[7].startswith("[reader] calls MaterialExtracts")
    assert lines[8].startswith("[main] task returned") and "HW3 covers ReAct." in lines[8]
    # A timed trace also shows the main agent's answer, a reply with no tool call.
    assert lines[9].startswith("[main] replies with 2 chars [")
    assert len(lines) == 10


def test_long_results_are_cut(sandbox):
    lines = []
    turn(sandbox, list(MAIN), list(READER), lines.append)
    read = next(line for line in lines if line.startswith("[reader] read_file returned"))
    assert re.search(r"\.\.\. \[\d+\.\d\d s\]$", read) and len(read) < MAX_TRACE_CHARS + 70


def test_the_turn_returns_the_final_state_with_or_without_a_trace(sandbox):
    with_trace = turn(sandbox, list(MAIN), list(READER), lambda line: None)
    assert with_trace["messages"][-1].text == "ok"


def test_no_trace_reports_nothing(sandbox, capsys):
    result = turn(sandbox, list(MAIN), list(READER), None)
    assert result["messages"][-1].text == "ok"
    assert capsys.readouterr().out == ""


def test_steps_number_each_model_reply_and_tool_result_with_its_agent_and_status(sandbox):
    lines, steps = [], []
    turn(sandbox, list(MAIN), list(READER), lines.append, steps.append)
    assert [s["n"] for s in steps] == list(range(1, len(steps) + 1))
    assert [(s["agent"], s["kind"], s.get("tool") or [c["name"] for c in s["tool_calls"]]) for s in steps] == [
        ("main", "model", ["write_file"]),
        ("main", "tool", "write_file"),
        ("main", "model", ["task"]),
        ("reader", "model", ["read_file"]),
        ("reader", "tool", "read_file"),
        ("reader", "model", ["read_file"]),
        ("reader", "tool", "read_file"),
        ("reader", "model", ["MaterialExtracts"]),
        ("main", "tool", "task"),
        ("main", "model", []),
    ]
    assert [s["status"] for s in steps if s["kind"] == "tool"] == ["denied", "ok", "denied", "ok"]
    # Steps keep the full text, up to MAX_STEP_CHARS; the text trace is unchanged.
    assert steps[4]["output"].count("HW3 covers ReAct.") == 30 and len(steps[4]["output"]) <= MAX_STEP_CHARS
    assert steps[-1]["text"] == "ok"
    assert len(lines) == 10 and lines[1].startswith("[main] DENIED write_file")


def test_a_model_step_carries_its_model_and_tokens(sandbox):
    reply = AIMessage(content="HW3 covers ReAct.", response_metadata={"model_name": "fake-model"},
                      usage_metadata={"input_tokens": 300, "output_tokens": 40, "total_tokens": 340,
                                      "input_token_details": {"cache_read": 200},
                                      "output_token_details": {"reasoning": 30}})
    steps = []
    turn(sandbox, [reply], [], None, steps.append)
    (step,) = steps
    assert (step["agent"], step["model"], step["text"], step["tool_calls"]) == ("main", "fake-model", "HW3 covers ReAct.", [])
    assert step["tokens"] == {"input_tokens": 300, "cached_input_tokens": 200, "output_tokens": 40,
                              "reasoning_tokens": 30, "total_tokens": 340}


def test_an_unreadable_call_shows_in_the_trace_and_the_steps(sandbox):
    from langchain_core.messages import AIMessage

    bad = AIMessage(content="", invalid_tool_calls=[{"type": "invalid_tool_call", "name": "MaterialExtracts",
                                                     "args": "{", "id": "bad-1", "error": "Unterminated string"}])
    lines, steps = [], []
    materials = sandbox / SEMESTER / CLASS / "materials"
    materials.mkdir(exist_ok=True)
    reader = build_reader(sandbox, SEMESTER, model=ScriptedChatModel(
        replies=[bad, tool_call("MaterialExtracts", summary="HW3 covers ReAct.", extracts=[])]))
    agent = build_main_agent(ScriptedChatModel(replies=[delegate(READER_NAME, "hw3?")]), sandbox, SEMESTER, subagents=[reader])
    context = Context("s1", CLASS)
    run_turn(agent, "hw3?", context=context, config={"configurable": {"thread_id": thread_id_for(context, SEMESTER)}},
             trace=lines.append, steps=steps.append)
    assert "[reader] UNREADABLE CALL MaterialExtracts: Unterminated string" in lines
    assert lines.index("[reader] UNREADABLE CALL MaterialExtracts: Unterminated string") < next(
        i for i, line in enumerate(lines) if line.startswith("[reader] calls MaterialExtracts"))
    (step,) = [s for s in steps if s.get("invalid_tool_calls")]
    assert step["agent"] == "reader" and step["invalid_tool_calls"][0]["error"] == "Unterminated string"


class SlowModel(ScriptedChatModel):
    """Takes `delay` seconds for each reply, so a test can see the model call timed."""

    delay: float = 0.0

    def _generate(self, *args, **kwargs):
        time.sleep(self.delay)
        return super()._generate(*args, **kwargs)


def test_every_step_has_started_at_and_seconds(sandbox):
    steps = []
    turn(sandbox, list(MAIN), list(READER), None, steps.append)
    for step in steps:
        assert isinstance(step["seconds"], float) and step["seconds"] >= 0
        datetime.fromisoformat(step["started_at"])
    # The task tool's time is the whole reader run, so it covers the reader's steps.
    task = next(s for s in steps if s.get("tool") == "task")
    reader_seconds = sum(s["seconds"] for s in steps if s["agent"] == "reader")
    assert task["seconds"] >= reader_seconds


def test_a_model_step_times_the_model_call_and_a_tool_step_the_tool(sandbox):
    reader = build_reader(sandbox, SEMESTER, model=SlowModel(
        delay=0.2, replies=[tool_call("MaterialExtracts", summary="HW3 covers ReAct.", extracts=[])]))
    agent = build_main_agent(SlowModel(delay=0.1, replies=[delegate(READER_NAME, "hw3?")]), sandbox, SEMESTER, subagents=[reader])
    context = Context("s1", CLASS)
    lines, steps = [], []
    run_turn(agent, "hw3?", context=context, config={"configurable": {"thread_id": thread_id_for(context, SEMESTER)}},
             trace=lines.append, steps=steps.append)
    main_call, reader_reply, task, answer = steps
    assert 0.1 <= main_call["seconds"] < 0.2 and 0.1 <= answer["seconds"] < 0.2
    assert 0.2 <= reader_reply["seconds"] < 0.3
    assert task["seconds"] >= 0.2  # it waits for the reader
    assert main_call["started_at"] < reader_reply["started_at"] < answer["started_at"]
    # The trace lines end with the same seconds.
    assert lines[0].startswith("[main] calls task") and lines[0].endswith(f"[{main_call['seconds']:.2f} s]")
    assert lines[-1] == f"[main] replies with 2 chars [{answer['seconds']:.2f} s]"


def test_a_reader_reply_in_plain_text_shows_in_a_timed_trace(sandbox):
    text = AIMessage(content="MaterialExtracts: Summary: HW3 covers ReAct.")
    lines = []
    turn(sandbox, [delegate(READER_NAME, "hw3?")],
         [text, tool_call("MaterialExtracts", summary="HW3 covers ReAct.", extracts=[])], lines.append)
    assert any(re.fullmatch(r"\[reader\] replies with 44 chars \[\d+\.\d\d s\]", line) for line in lines)


def test_steps_are_not_timed_outside_run_turn(sandbox):
    from agent.timing import _TIMINGS
    turn(sandbox, list(MAIN), list(READER), None, None)
    assert _TIMINGS.get() is None


def used(message: AIMessage, input_tokens: int) -> AIMessage:
    message.usage_metadata = {"input_tokens": input_tokens, "output_tokens": 10, "total_tokens": input_tokens + 10}
    return message


def test_each_model_step_says_how_full_its_context_window_was(sandbox):
    # The main model's profile gives its window; the reader's model has none and no name, so it has no limit.
    main = ScriptedChatModel(profile={"max_input_tokens": 200_000}, replies=[
        used(delegate(READER_NAME, "hw3?"), 28_000), used(AIMessage(content="ok"), 2_468)])
    reader = build_reader(sandbox, SEMESTER, model=ScriptedChatModel(replies=[
        used(tool_call("MaterialExtracts", summary="HW3 covers ReAct.", extracts=[]), 5_000)]))
    agent = build_main_agent(main, sandbox, SEMESTER, subagents=[reader])
    context = Context("s1", CLASS)
    lines, steps = [], []
    run_turn(agent, "hw3?", context=context, config={"configurable": {"thread_id": thread_id_for(context, SEMESTER)}},
             trace=lines.append, steps=steps.append)
    main_call, reader_reply, task, answer = steps
    assert (main_call["context_tokens"], main_call["context_limit"], main_call["context_pct"]) == (28_000, 200_000, 14.0)
    assert (answer["context_tokens"], answer["context_pct"]) == (2_468, 1.23)
    assert (reader_reply["context_tokens"], reader_reply["context_limit"], reader_reply["context_pct"]) == (5_000, None, None)
    assert "context_pct" not in task
    # The trace lines: 14% and over shows whole percents, under 10% one decimal, an unknown limit nothing.
    assert re.fullmatch(r"\[main\] calls task .* \[\d+\.\d\d s, ctx 14%\]", lines[0])
    assert re.fullmatch(r"\[main\] replies with 2 chars \[\d+\.\d\d s, ctx 1\.2%\]", lines[-1])
    assert any(re.fullmatch(r"\[reader\] calls MaterialExtracts .* \[\d+\.\d\d s\]", line) for line in lines)


def test_a_model_step_without_usage_has_no_context_tokens(sandbox):
    steps = []
    turn(sandbox, list(MAIN), list(READER), None, steps.append)
    assert all(s["context_tokens"] is None and s["context_pct"] is None for s in steps if s["kind"] == "model")
