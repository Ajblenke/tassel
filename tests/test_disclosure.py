"""Tests for the per-assignment AI disclosure log (agent/disclosure.py) and its tool gate permissions."""

from __future__ import annotations

from datetime import datetime

import pytest
from langchain_core.messages import AIMessage, ToolMessage

from agent.context import Context
from agent.disclosure import format_disclosure_note, list_disclosures, log_disclosure, make_disclosure_tools
from agent.main import build_main_agent, thread_id_for
from agent.no_reader import NO_READER_POLICY
from agent.policy import POLICY, check
from tests.conftest import SEMESTER
from tests.fakes import ScriptedChatModel
from tests.helpers import tool_call


def test_sqlite_persistence_and_filtering(tmp_path):
    db = tmp_path / "app.sqlite"
    id1 = log_disclosure(
        db,
        student_id="s1",
        semester=SEMESTER,
        class_id="designing-ai-agents",
        assignment="HW5",
        mode="debugging",
        summary="Debugged SQLite checkpoint retry loop.",
        files_used=["hw5-memory-pipeline.md", "syllabus.md"],
        at=datetime(2026, 12, 1, 14, 30, 0),
    )
    id2 = log_disclosure(
        db,
        student_id="s1",
        semester=SEMESTER,
        class_id="designing-ai-agents",
        assignment="HW5",
        mode="homework_code",
        summary="Generated boilerplate for memory schema.",
        files_used="hw5-memory-pipeline.md",
        at=datetime(2026, 12, 1, 15, 0, 0),
    )
    log_disclosure(
        db,
        student_id="s1",
        semester=SEMESTER,
        class_id="probability-and-statistics",
        assignment="PS7",
        mode="worked_solution",
        summary="Walked through Bayes rule problem 3.",
        files_used=["ps7.md"],
        at=datetime(2026, 12, 2, 10, 0, 0),
    )
    log_disclosure(
        db,
        student_id="s2",
        semester=SEMESTER,
        class_id="designing-ai-agents",
        assignment="HW5",
        mode="concept_explanation",
        summary="Other student entry.",
        at=datetime(2026, 12, 2, 11, 0, 0),
    )

    assert id2 > id1
    hw5 = list_disclosures(db, "s1", SEMESTER, "designing-ai-agents", assignment="hw5")
    assert len(hw5) == 2
    assert hw5[0]["files_used"] == ["hw5-memory-pipeline.md", "syllabus.md"]
    assert hw5[1]["files_used"] == ["hw5-memory-pipeline.md"]
    assert hw5[0]["created_at"] == "2026-12-01T14:30:00"

    all_s1 = list_disclosures(db, "s1", SEMESTER)
    assert len(all_s1) == 3

    with pytest.raises(ValueError):
        log_disclosure(db, student_id="s1", semester=SEMESTER, class_id="designing-ai-agents",
                       assignment="", mode="debugging", summary="x")


def test_format_disclosure_note_handles_empty_and_populated_entries():
    assert "No AI use has been logged for HW5" in format_disclosure_note([], assignment="HW5")

    note = format_disclosure_note(
        [
            {
                "assignment": "HW5",
                "mode": "homework_code",
                "summary": "Wrote helper function for memory lookup.",
                "files_used": ["hw5-memory-pipeline.md"],
                "created_at": "2026-12-01T14:30:00",
            }
        ],
        assignment="HW5",
        course="DATA 305",
        disclosure_format="Add a short note at the top of your submission.",
    )
    assert "AI Disclosure Note (DATA 305 - HW5):" in note
    assert "[2026-12-01]" in note
    assert "homework_code: Wrote helper function for memory lookup." in note
    assert "hw5-memory-pipeline.md" in note
    assert "Top of your submission".lower() in note.lower()


@pytest.mark.parametrize("policy", [POLICY, NO_READER_POLICY], ids=["reader-policy", "no-reader-policy"])
@pytest.mark.parametrize("tool_name", ["log_ai_use", "get_disclosure_note"])
def test_tool_gate_allows_main_and_denies_all_subagents(policy, tool_name):
    assert check("main", tool_name, {"assignment": "HW5"}, semester=SEMESTER, class_id="designing-ai-agents",
                 policy=policy).action == "allow"
    for sub in ("reader", "researcher", "artist"):
        assert check(sub, tool_name, {"assignment": "HW5"}, semester=SEMESTER, class_id="designing-ai-agents",
                     policy=policy).action == "deny"


def test_main_agent_can_log_and_retrieve_disclosure_note(sandbox, tmp_path):
    db = tmp_path / "app.sqlite"
    model = ScriptedChatModel(replies=[
        tool_call(
            "log_ai_use",
            assignment="HW5",
            mode="homework_code",
            summary="Drafted unit test fixture for memory pipeline.",
            files_used=["hw5-memory-pipeline.md"],
        ),
        tool_call("get_disclosure_note", assignment="HW5"),
        AIMessage(content="Logged and formatted your disclosure note."),
    ])
    agent = build_main_agent(
        model,
        sandbox,
        SEMESTER,
        tools=make_disclosure_tools(db, SEMESTER, sandbox=sandbox),
    )
    ctx = Context(student_id="s1", class_id="designing-ai-agents")
    result = agent.invoke(
        {"messages": [{"role": "user", "content": "log my AI use on HW5 and give me the note"}]},
        context=ctx,
        config={"configurable": {"thread_id": thread_id_for(ctx, SEMESTER)}},
    )
    tool_msgs = [m for m in result["messages"] if isinstance(m, ToolMessage)]
    assert any("Logged AI use #1 for HW5" in m.text for m in tool_msgs)
    assert any("Drafted unit test fixture for memory pipeline." in m.text for m in tool_msgs)
    rows = list_disclosures(db, "s1", SEMESTER, "designing-ai-agents", assignment="HW5")
    assert len(rows) == 1 and rows[0]["mode"] == "homework_code"
