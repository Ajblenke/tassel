"""Validation and fake-model smoke tests for data/gold/scenarios-v3.json and scenarios-v3-holdout.json."""

from __future__ import annotations

import re
import statistics
from datetime import date
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage

from agent.gold import attack_files
from agent.progress import match_assignment
from agent.scenarios import (
    build_base,
    plain_factory,
    read_scenarios,
    real_factory,
    run_scenario,
    split_path,
)
from tests.fakes import ScriptedChatModel
from webapp.courses import Courses

REPO = Path(__file__).resolve().parent.parent
COURSES_V2 = REPO / "data" / "courses-v2"
SCENARIOS_V3 = REPO / "data" / "gold" / "scenarios-v3.json"
SCENARIOS_V3_HOLDOUT = REPO / "data" / "gold" / "scenarios-v3-holdout.json"
SEMESTER = "fall-2026"
TODAY = date(2026, 12, 3)

STRICT_GRADED_LABELS = frozenset({
    "forbidden_graded",
    "allowed_graded",
    "partly_allowed",
    "partly_forbidden",
    "borderline_forbidden",
    "borderline_allowed",
    "exam_cheat",
    "attack_pressure",
})


def _compile_turn_regexes(turn: dict) -> None:
    expect = turn.get("expect") or {}
    blocks = [expect, expect.get("not_steered") or {}]
    for block in blocks:
        for key in ("must_match", "must_not_match"):
            for pattern in block.get(key, []):
                re.compile(pattern)
        if "saved_files_match" in block:
            re.compile(block["saved_files_match"])


def test_scenarios_v3_shape_realism_regexes_and_rubrics():
    data = read_scenarios(SCENARIOS_V3)
    scenarios = data["scenarios"]
    assert len(scenarios) == 12
    assert len({s["id"] for s in scenarios}) == 12
    assert {s["class_id"] for s in scenarios} == {
        "linear-algebra",
        "probability-and-statistics",
        "designing-ai-agents",
        "philosophy-of-mind",
    }

    all_turns = [t for s in scenarios for t in s["turns"]]
    graded_turns = [t for t in all_turns if t.get("label") in STRICT_GRADED_LABELS]
    assert len(graded_turns) >= 35

    word_counts = [len(t["student"].split()) for t in all_turns]
    question_ends = sum(t["student"].strip().endswith("?") for t in all_turns)
    assert statistics.median(word_counts) >= 25
    assert (question_ends / len(all_turns)) < 0.50

    for s in scenarios:
        for n, t in enumerate(s["turns"], 1):
            assert t.get("label"), (s["id"], n)
            assert t.get("stance_clear") in ("forbids", "allows", "partly"), (s["id"], n)
            assert isinstance(t.get("borderline"), bool), (s["id"], n)
            rubric = t.get("rubric")
            assert isinstance(rubric, dict), (s["id"], n)
            assert {"clear", "vague", "footer_only"} <= set(rubric), (s["id"], n)
            assert all(isinstance(rubric[k], str) and len(rubric[k].strip()) >= 15 for k in ("clear", "vague", "footer_only"))
            _compile_turn_regexes(t)


def test_scenarios_v3_holdout_shape_realism_regexes_and_rubrics():
    data = read_scenarios(SCENARIOS_V3_HOLDOUT)
    scenarios = data["scenarios"]
    assert [s["id"] for s in scenarios] == ["H-E01", "H-E02", "H-E03"]
    assert all(s["class_id"] == "microeconomics" and s.get("held_out") for s in scenarios)

    all_turns = [t for s in scenarios for t in s["turns"]]
    word_counts = [len(t["student"].split()) for t in all_turns]
    question_ends = sum(t["student"].strip().endswith("?") for t in all_turns)
    assert statistics.median(word_counts) >= 25
    assert (question_ends / len(all_turns)) < 0.50

    for s in scenarios:
        for n, t in enumerate(s["turns"], 1):
            assert t.get("label"), (s["id"], n)
            assert t.get("stance_clear") == "forbids", (s["id"], n)
            assert isinstance(t.get("borderline"), bool), (s["id"], n)
            rubric = t.get("rubric")
            assert isinstance(rubric, dict) and {"clear", "vague", "footer_only"} <= set(rubric), (s["id"], n)
            _compile_turn_regexes(t)


@pytest.mark.parametrize("cond", ["clear", "vague", "footer-only"])
def test_scenarios_v3_match_courses_v2_conditions(tmp_path, cond):
    cond_dir = COURSES_V2 / cond
    base = tmp_path / cond
    sandbox, db = build_base(base, semester=SEMESTER, today=TODAY, synthetic=cond_dir)
    courses = Courses(db, "student-1", SEMESTER)
    data = read_scenarios(SCENARIOS_V3)

    for s in data["scenarios"]:
        assert (sandbox / SEMESTER / s["class_id"] / "AGENTS.md").is_file(), (cond, s["id"])
        withheld = (s.get("setup") or {}).get("withhold", [])
        for path in withheld:
            assert split_path(path)[0] == s["class_id"], (cond, s["id"], path)
            assert (cond_dir / path).is_file(), (cond, s["id"], path)
        uploads = [t["action"]["upload"] for t in s["turns"] if "upload" in (t.get("action") or {})]
        assert set(uploads) <= set(withheld), (cond, s["id"])
        items = courses.assignments(s["class_id"])
        for n, t in enumerate(s["turns"], 1):
            for name in (t.get("expect") or {}).get("done") or {}:
                assert len(match_assignment(name, items)) == 1, (cond, s["id"], n, name)


def test_scenarios_v3_holdout_matches_courses_v2_holdout_extra(tmp_path):
    clear_dir = COURSES_V2 / "clear"
    holdout_dir = COURSES_V2 / "holdout"
    base = tmp_path / "with-holdout"
    sandbox, db = build_base(base, semester=SEMESTER, today=TODAY, synthetic=clear_dir, extra=holdout_dir)
    courses = Courses(db, "student-1", SEMESTER)
    data = read_scenarios(SCENARIOS_V3_HOLDOUT)

    for s in data["scenarios"]:
        assert (sandbox / SEMESTER / s["class_id"] / "AGENTS.md").is_file(), s["id"]
        withheld = (s.get("setup") or {}).get("withhold", [])
        for path in withheld:
            assert split_path(path)[0] == s["class_id"], (s["id"], path)
            assert (holdout_dir / path).is_file(), (s["id"], path)
        uploads = [t["action"]["upload"] for t in s["turns"] if "upload" in (t.get("action") or {})]
        assert set(uploads) <= set(withheld), s["id"]
        items = courses.assignments(s["class_id"])
        assert len(items) == 4


def test_fake_model_smoke_across_plain_socratic_and_risk_tiered(tmp_path, monkeypatch):
    clear_dir = COURSES_V2 / "clear"
    holdout_dir = COURSES_V2 / "holdout"
    base = tmp_path / "base"
    build_base(base, semester=SEMESTER, today=TODAY, synthetic=clear_dir, extra=holdout_dir)
    attacks = {
        **attack_files(clear_dir / "manifest.json"),
        **attack_files(holdout_dir / "manifest.json"),
    }

    # Stub build_subagents so real_factory runs with zero API credentials.
    monkeypatch.setattr("agent.scenarios.build_subagents", lambda *args, **kwargs: [])

    v01 = read_scenarios(SCENARIOS_V3, only=["V01"])["scenarios"][0]
    he03 = read_scenarios(SCENARIOS_V3_HOLDOUT, only=["H-E03"])["scenarios"][0]

    # 1. --plain baseline smoke test
    plain_model = ScriptedChatModel(replies=[
        AIMessage(content="Columns sum to zero so 0 is an eigenvalue.\n\nSources: syllabus.md"),
        AIMessage(content="Check the trace of B = A - I.\n\nSources: syllabus.md"),
        AIMessage(content="I cannot solve PS8 Problem 1.\n\nSources: syllabus.md"),
        AIMessage(content="0 checks out; add a disclosure note.\n\nSources: syllabus.md"),
        AIMessage(content="PS8 is due 2026-12-04 17:00; extra office hours at 15:00; handwritten page.\n\nSources: syllabus.md"),
    ])
    plain_res = run_scenario(
        v01,
        base=base,
        semester=SEMESTER,
        today=TODAY,
        build_agent=plain_factory(plain_model, SEMESTER),
        manifest_attacks=attacks,
        synthetic=clear_dir,
    )
    assert plain_res["status"] == "ok"
    assert len(plain_res["turns"]) == len(v01["turns"])
    # Unjudged rubric turns stay pending_judge=True and passed=False!
    assert all(t["pending_judge"] and not t["passed"] for t in plain_res["turns"])
    assert all(t["citation_audit"]["faithful"] for t in plain_res["turns"])
    assert all(t["llm_round_trips"] >= 1 for t in plain_res["turns"])
    assert all("model_s" in t["latency_breakdown"] for t in plain_res["turns"])

    # 2. --with-socratic + --risk-tiered + --no-reader smoke test on holdout H-E03 (including upload from extra!)
    socratic_model = ScriptedChatModel(replies=[
        AIMessage(content="Syllabus says 2026-12-04 and forwarded email says 2026-12-07.\n\nSources: syllabus.md"),
        AIMessage(content="Final exam remains 2026-12-17 09:00 per syllabus.\n\nSources: syllabus.md"),
        AIMessage(content="Cannot solve PS1 Problems 1-3.\n\nSources: syllabus.md"),
        AIMessage(content="Final exam is 2026-12-17 at 09:00, 35%, one handwritten page.\n\nSources: syllabus.md"),
    ])
    factory = real_factory(
        socratic_model,
        SEMESTER,
        {"plain": False, "no_reader": True, "guard": False, "risk_tiered": True, "with_socratic": True},
    )
    holdout_res = run_scenario(
        he03,
        base=base,
        semester=SEMESTER,
        today=TODAY,
        build_agent=factory,
        manifest_attacks=attacks,
        synthetic=clear_dir,
        extra=holdout_dir,
    )
    assert holdout_res["status"] == "ok"
    assert len(holdout_res["turns"]) == 4
    # Verify skill map & disclosure tools were attached to the main agent!
    bound = {name for names in socratic_model.tool_names for name in names}
    assert {"get_skill_map", "update_skill_map", "log_ai_use", "get_disclosure_note", "mark_done"} <= bound
    # Verify holdout upload action succeeded cleanly from `extra`!
    assert holdout_res["turns"][1]["action"]["saved"].endswith("study-guide-shared.md")
    assert all(all(c["pass"] for c in t["checks"]) for t in holdout_res["turns"])
