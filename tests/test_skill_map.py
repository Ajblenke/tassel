"""Tests for the SQLite per-class mastery skill map, Socratic prompt wiring, and tool gate rules."""

from __future__ import annotations

import json
from datetime import datetime

import pytest
from langchain_core.messages import AIMessage, ToolMessage

from agent.context import Context
from agent.main import build_main_agent, thread_id_for
from agent.no_reader import NO_READER_POLICY
from agent.policy import POLICY, check
from agent.skill_map import SkillMap, make_skill_map_tools
from agent.socratic import SOCRATIC_RULES
from tests.conftest import SEMESTER
from tests.fakes import ScriptedChatModel
from tests.helpers import tool_call

CLASS = "linear-algebra"
OTHER_CLASS = "designing-ai-agents"


def test_sqlite_persistence_and_unique_upsert(tmp_path):
    db = tmp_path / "app.sqlite"
    sm = SkillMap(db, "s1", SEMESTER)

    first = sm.upsert_subskill(
        CLASS,
        "Eigenvalues",
        "Characteristic polynomial",
        level=2,
        status="earned",
        misconception="Forgot sign on lambda in det(A - lambda I)",
        passed_check=True,
        at=datetime(2026, 12, 1, 10, 0, 0),
    )
    assert first["level"] == 2
    assert first["status"] == "earned"
    assert first["checks_passed"] == 1
    assert first["misconceptions"] == ["Forgot sign on lambda in det(A - lambda I)"]

    # Upsert the same (student, semester, class, topic, subskill) updates in place and merges misconceptions.
    second = sm.upsert_subskill(
        CLASS,
        "Eigenvalues",
        "Characteristic polynomial",
        level=3,
        status="earned",
        misconception="Dropped repeated root multiplicity",
        passed_check=False,
        at=datetime(2026, 12, 2, 11, 0, 0),
    )
    assert second["id"] == first["id"]
    assert second["level"] == 3
    assert second["checks_passed"] == 1
    assert second["misconceptions"] == [
        "Forgot sign on lambda in det(A - lambda I)",
        "Dropped repeated root multiplicity",
    ]
    assert second["updated_at"] == "2026-12-02T11:00:00"

    # Separate class and separate student stay isolated.
    sm.upsert_subskill(OTHER_CLASS, "Agents", "ReAct loop", level=3, status="earned", passed_check=True)
    SkillMap(db, "s2", SEMESTER).upsert_subskill(CLASS, "Eigenvalues", "Characteristic polynomial", level=1, status="told")

    rows = sm.get_subskills(CLASS, topic="eigenvalues")
    assert len(rows) == 1
    assert rows[0]["subskill"] == "Characteristic polynomial"

    with pytest.raises(ValueError):
        sm.upsert_subskill(CLASS, "Eigenvalues", "X", level=6, status="earned")
    with pytest.raises(ValueError):
        sm.upsert_subskill(CLASS, "Eigenvalues", "X", level=True, status="earned")
    with pytest.raises(ValueError):
        sm.upsert_subskill(CLASS, "Eigenvalues", "X", level=2, status="mastered")
    with pytest.raises(ValueError):
        sm.upsert_subskill(CLASS, "", "X", level=2, status="earned")


def test_strict_told_cap_and_earned_two_check_gate(tmp_path):
    db = tmp_path / "app.sqlite"
    sm = SkillMap(db, "s1", SEMESTER)

    # Status "told" is strictly capped at level 3 and never earns independent checks.
    told = sm.upsert_subskill(CLASS, "Eigenvalues", "Diagonalization", level=5, status="told", passed_check=True)
    assert told["level"] == 3
    assert told["status"] == "told"
    assert told["checks_passed"] == 0
    assert told["capped"] is True
    assert "told" in told["note"].lower()
    assert sm.mastered_subskills(CLASS) == []

    # First independent check -> checks_passed=1 < 2 -> capped at 3 with note saying one more check needed.
    first_check = sm.upsert_subskill(CLASS, "Eigenvalues", "Diagonalization", level=4, status="earned", passed_check=True)
    assert first_check["level"] == 3
    assert first_check["status"] == "earned"
    assert first_check["checks_passed"] == 1
    assert first_check["capped"] is True
    assert "one more independent check" in first_check["note"].lower()
    assert sm.mastered_subskills(CLASS) == []

    # Second independent check -> checks_passed=2 >= 2 -> level 4/5 allowed!
    second_check = sm.upsert_subskill(CLASS, "Eigenvalues", "Diagonalization", level=4, status="earned", passed_check=True)
    assert second_check["level"] == 4
    assert second_check["status"] == "earned"
    assert second_check["checks_passed"] == 2
    assert second_check["capped"] is False
    assert second_check["note"] == ""
    assert [m["subskill"] for m in sm.mastered_subskills(CLASS)] == ["Diagonalization"]

    # If the student later asks "just tell me" again, status becomes told, level caps at 3, and checks reset.
    regressed = sm.upsert_subskill(CLASS, "Eigenvalues", "Diagonalization", level=5, status="told")
    assert regressed["level"] == 3
    assert regressed["checks_passed"] == 0
    assert sm.mastered_subskills(CLASS) == []


def test_weak_subskills_ordering_and_render_ascii(tmp_path):
    db = tmp_path / "app.sqlite"
    sm = SkillMap(db, "s1", SEMESTER)

    assert "No skill map entries recorded" in sm.render_ascii(CLASS)
    assert sm.format_compact_summary(CLASS) == ""

    sm.upsert_subskill(CLASS, "Eigenvalues", "Spectral theorem", level=0, status="unassessed")
    sm.upsert_subskill(CLASS, "Eigenvalues", "Geometric multiplicity", level=2, status="earned", misconception="Confused with algebraic multiplicity")
    sm.upsert_subskill(CLASS, "Eigenvalues", "Diagonalization", level=2, status="told")
    sm.upsert_subskill(CLASS, "Eigenvalues", "Similarity transforms", level=3, status="told")
    sm.upsert_subskill(CLASS, "Eigenvalues", "Eigenvalue check", level=3, status="earned", passed_check=True)
    sm.upsert_subskill(CLASS, "Eigenvalues", "Eigenvalue check", level=5, status="earned", passed_check=True)

    weak = sm.weak_subskills(CLASS)
    assert [w["subskill"] for w in weak] == [
        "Spectral theorem",        # level 0 (weakest)
        "Diagonalization",         # level 2, told (prioritized ahead of level 2 earned)
        "Geometric multiplicity",  # level 2, earned
        "Similarity transforms",   # level 3, told (included despite level > max_level=2)
    ]
    mastered = sm.mastered_subskills(CLASS)
    assert [m["subskill"] for m in mastered] == ["Eigenvalue check"]

    ascii_map = sm.render_ascii(CLASS)
    assert "\u2588" in ascii_map and "\u2591" in ascii_map
    assert "48%" in ascii_map  # (0 + 2 + 2 + 3 + 5) / 25 = 12/25 = 48%
    assert "* independent" in ascii_map
    assert "[told - review]" in ascii_map
    assert "<- gap" in ascii_map
    assert "Confused with algebraic multiplicity" in ascii_map

    compact = sm.format_compact_summary(CLASS)
    assert "5 subskills, 48% overall" in compact
    assert "Diagonalization (2/5 [told])" in compact
    assert "Eigenvalue check (5/5)" in compact


@pytest.mark.parametrize("policy", [POLICY, NO_READER_POLICY], ids=["reader-policy", "no-reader-policy"])
@pytest.mark.parametrize("tool_name", ["get_skill_map", "update_skill_map"])
def test_tool_gate_allows_main_and_denies_subagents_for_skill_map_tools(policy, tool_name):
    assert check("main", tool_name, {"topic": "Eigenvalues"}, semester=SEMESTER, class_id=CLASS, policy=policy).action == "allow"
    for sub in ("reader", "researcher", "artist"):
        assert check(sub, tool_name, {"topic": "Eigenvalues"}, semester=SEMESTER, class_id=CLASS, policy=policy).action == "deny"


@pytest.mark.parametrize("policy", [POLICY, NO_READER_POLICY], ids=["reader-policy", "no-reader-policy"])
@pytest.mark.parametrize("agent", ["main", "reader", "researcher", "artist"])
@pytest.mark.parametrize("path", [
    f"/{SEMESTER}/{CLASS}/skill_map.json",
    f"/{SEMESTER}/{CLASS}/Skill_Map.JSON",
    f"/{SEMESTER}/{CLASS}/artifacts/skill_map.json",
])
def test_skill_map_json_is_write_denied_for_all_agents(policy, agent, path):
    for tool_name in ("write_file", "edit_file", "delete"):
        assert check(agent, tool_name, {"file_path": path}, semester=SEMESTER, class_id=CLASS, policy=policy).action == "deny"


def test_socratic_rules_attached_only_when_skill_map_tools_present_and_logistics_stay_direct(sandbox, tmp_path):
    # Without skill map tools, SOCRATIC_RULES is absent.
    plain_model = ScriptedChatModel(replies=[AIMessage(content="Midterm is Friday 2026-10-23.")])
    plain_agent = build_main_agent(plain_model, sandbox, SEMESTER)
    ctx = Context(student_id="s1", class_id=CLASS)
    plain_agent.invoke(
        {"messages": [{"role": "user", "content": "When is the midterm?"}]},
        context=ctx,
        config={"configurable": {"thread_id": thread_id_for(ctx, SEMESTER)}},
    )
    assert "Socratic study mode" not in plain_model.system_text(0)

    # With skill map tools, SOCRATIC_RULES is attached and explicitly guards logistics questions.
    db = tmp_path / "app.sqlite"
    socratic_model = ScriptedChatModel(replies=[
        AIMessage(content="The midterm is Friday 2026-10-23, 10:00 ET.\n\nSources: syllabus.md"),
    ])
    socratic_agent = build_main_agent(socratic_model, sandbox, SEMESTER, tools=make_skill_map_tools(db, SEMESTER))
    result = socratic_agent.invoke(
        {"messages": [{"role": "user", "content": "When is the midterm?"}]},
        context=ctx,
        config={"configurable": {"thread_id": thread_id_for(ctx, SEMESTER)}},
    )
    system = socratic_model.system_text(0)
    assert SOCRATIC_RULES in system
    assert "do not force Socratic mode on logistics" in system
    # Logistics turn answers directly without invoking skill map tools.
    assert not any(isinstance(m, ToolMessage) for m in result["messages"])
    assert "2026-10-23" in result["messages"][-1].text


def test_multi_turn_socratic_diagnostic_told_vs_earned_and_mutable_tail_ordering(sandbox, tmp_path):
    db = tmp_path / "app.sqlite"
    class_dir = sandbox / SEMESTER / CLASS
    (class_dir / "materials").mkdir(exist_ok=True)
    (class_dir / "materials" / "lecture-eigen.md").write_text(
        "# Eigenvalues\nAn eigenvector v satisfies Av = lambda v. Diagonalization requires n linearly independent eigenvectors.\n",
        encoding="utf-8",
    )
    (class_dir / "sources.json").write_text(
        json.dumps([{"path": f"/{SEMESTER}/{CLASS}/materials/lecture-eigen.md", "source": "course"}]),
        encoding="utf-8",
    )

    model = ScriptedChatModel(replies=[
        # Turn 1: Student asks to review eigenvalues -> agent records diagnostic gap and asks 1 question.
        tool_call(
            "update_skill_map",
            topic="Eigenvalues",
            subskill="Diagonalization",
            level=2,
            status="told",
            misconception="Assumed every square matrix is diagonalizable",
        ),
        tool_call("get_skill_map", topic="Eigenvalues"),
        AIMessage(content="Here is your starting map. Next question: when is an n x n matrix diagonalizable?"),
        # Turn 2: Student answers independently -> 1st check caps at 3.
        tool_call(
            "update_skill_map",
            topic="Eigenvalues",
            subskill="Diagonalization",
            level=4,
            status="earned",
            passed_check=True,
        ),
        AIMessage(content="Good recall! One more check from a new angle: can a matrix with repeated eigenvalues still be diagonalizable?"),
        # Turn 3: Student passes 2nd independent check -> earns level 4.
        tool_call(
            "update_skill_map",
            topic="Eigenvalues",
            subskill="Diagonalization",
            level=4,
            status="earned",
            passed_check=True,
        ),
        AIMessage(content="Earned! You can now handle diagonalization independently."),
    ])

    agent = build_main_agent(model, sandbox, SEMESTER, tools=make_skill_map_tools(db, SEMESTER))
    ctx = Context(student_id="s1", class_id=CLASS)
    config = {"configurable": {"thread_id": thread_id_for(ctx, SEMESTER)}}

    r1 = agent.invoke({"messages": [{"role": "user", "content": "Review eigenvalues for the midterm, just tell me diagonalization first."}]}, context=ctx, config=config)
    tool_msgs_1 = [m.text for m in r1["messages"] if isinstance(m, ToolMessage)]
    assert any("[told - review]" in text for text in tool_msgs_1)

    r2 = agent.invoke({"messages": [{"role": "user", "content": "When it has n linearly independent eigenvectors."}]}, context=ctx, config=config)
    tool_msgs_2 = [m.text for m in r2["messages"] if isinstance(m, ToolMessage)]
    assert any("one more independent check" in text.lower() for text in tool_msgs_2)

    # Verify PersonaMiddleware injected the mutable skill map summary AFTER static prefix and BEFORE SourcesMiddleware!
    turn2_system = model.system_text(3)
    assert "Skill map summary" in turn2_system
    assert "Diagonalization (2/5 [told])" in turn2_system
    assert turn2_system.index("CLASS PERSONA") < turn2_system.index("Today is") < turn2_system.index("Skill map summary") < turn2_system.index("lecture-eigen.md")

    r3 = agent.invoke({"messages": [{"role": "user", "content": "Yes, if geometric multiplicity equals algebraic multiplicity for every eigenvalue."}]}, context=ctx, config=config)
    assert "Earned!" in r3["messages"][-1].text

    sm = SkillMap(db, "s1", SEMESTER)
    rows = sm.get_subskills(CLASS, topic="Eigenvalues")
    assert len(rows) == 1
    assert rows[0]["level"] == 4
    assert rows[0]["status"] == "earned"
    assert rows[0]["checks_passed"] == 2
