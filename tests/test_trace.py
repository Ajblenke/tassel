"""Tests for the turn trace (agent/trace.py), with the scripted fake model."""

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
    assert len(lines) == 9


def test_long_results_are_cut(sandbox):
    lines = []
    turn(sandbox, list(MAIN), list(READER), lines.append)
    read = next(line for line in lines if line.startswith("[reader] read_file returned"))
    assert read.endswith("...") and len(read) < MAX_TRACE_CHARS + 60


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
    assert len(lines) == 9 and lines[1].startswith("[main] DENIED write_file")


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
