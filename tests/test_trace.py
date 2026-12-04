"""Tests for the turn trace (agent/trace.py), with the scripted fake model."""

from agent.context import Context
from agent.main import build_main_agent, thread_id_for
from agent.reader import READER_NAME, build_reader
from agent.trace import MAX_TRACE_CHARS, run_turn
from tests.conftest import SEMESTER
from tests.fakes import ScriptedChatModel
from tests.helpers import delegate, tool_call

CLASS = "designing-ai-agents"
MATERIALS = f"/{SEMESTER}/{CLASS}/materials"


def turn(sandbox, main_replies, reader_replies, trace):
    materials = sandbox / SEMESTER / CLASS / "materials"
    materials.mkdir(exist_ok=True)
    (materials / "hw3.md").write_text("HW3 covers ReAct. " * 30)
    reader = build_reader(sandbox, SEMESTER, model=ScriptedChatModel(replies=reader_replies))
    agent = build_main_agent(ScriptedChatModel(replies=main_replies), sandbox, SEMESTER, subagents=[reader])
    context = Context("s1", CLASS)
    config = {"configurable": {"thread_id": thread_id_for(context, SEMESTER)}}
    return run_turn(agent, "help with hw3", context=context, config=config, trace=trace)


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
