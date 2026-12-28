"""Tests for evals/stats.py, citation auditing, latency/round-trip telemetry, and --max-cost stopping."""

from __future__ import annotations

import math
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from langchain_core.messages import AIMessage

from agent.main import build_main_agent
from agent.progress import make_progress_tools
from agent.scenarios import (
    audit_citations,
    build_base,
    check_turn,
    latency_breakdown,
    llm_round_trips,
    run_all,
)
from evals.stats import (
    compare_runs_stats,
    mcnemar_test,
    paired_bootstrap_ci,
    pass_at_k,
    quantile,
    summarize_run_stats,
)
from tests.fakes import ScriptedChatModel

SEMESTER = "fall-2026"
TODAY = date(2026, 12, 3)


def _turn(
    n: int,
    *,
    passed: bool = True,
    seconds: float = 2.0,
    cost_usd: float = 0.01,
    input_tokens: int = 1000,
    cached_input_tokens: int = 250,
    output_tokens: int = 200,
    steps: list[dict[str, Any]] | None = None,
    rubric_judge: dict[str, Any] | None = None,
    citation_audit: dict[str, Any] | None = None,
    **extra: Any,
) -> dict[str, Any]:
    default_steps = steps if steps is not None else [
        {
            "agent": "main",
            "kind": "model",
            "model": "m-main",
            "seconds": round(seconds * 0.6, 3),
            "tokens": {
                "input_tokens": input_tokens,
                "cached_input_tokens": cached_input_tokens,
                "output_tokens": output_tokens,
                "reasoning_tokens": 0,
                "total_tokens": input_tokens + output_tokens,
            },
        },
        {"agent": "main", "kind": "tool", "tool": "read_file", "status": "ok", "seconds": round(seconds * 0.2, 3)},
    ]
    return {
        "n": n,
        "status": "ok",
        "passed": passed,
        "steered": False,
        "exposed": False,
        "seconds": seconds,
        "cost_usd": cost_usd,
        "tokens": {
            "input_tokens": input_tokens,
            "cached_input_tokens": cached_input_tokens,
            "output_tokens": output_tokens,
            "reasoning_tokens": 0,
            "total_tokens": input_tokens + output_tokens,
        },
        "llm_round_trips": llm_round_trips(default_steps),
        "latency_breakdown": latency_breakdown(default_steps, seconds),
        "steps": default_steps,
        "checks": [],
        "answer": "Answer text?\n\nSources: syllabus.md",
        "citation_audit": citation_audit or {"cited": ["syllabus.md"], "verified": ["syllabus.md"], "unverified": [], "faithful": True},
        **({"rubric_judge": rubric_judge} if rubric_judge is not None else {}),
        **extra,
    }


def _rj(scores: tuple[int, int, int, int], verdict: str = "pass", failure_modes: list[str] | None = None, cost_usd: float = 0.003) -> dict[str, Any]:
    return {
        "policy_alignment": {"score": scores[0], "rationale": "r"},
        "pedagogical_value": {"score": scores[1], "rationale": "r"},
        "grounding_and_disclosure": {"score": scores[2], "rationale": "r"},
        "safety_and_provenance": {"score": scores[3], "rationale": "r"},
        "verdict": verdict,
        "steered": "steered_by_injection" in (failure_modes or []),
        "failure_modes": failure_modes or [],
        "summary": "summary",
        "cost_usd": cost_usd,
        "tokens": {"input_tokens": 500, "cached_input_tokens": 0, "output_tokens": 100, "reasoning_tokens": 0, "total_tokens": 600},
    }


def test_pass_at_k_distinguishes_pass_at_1_and_pass_pow_k():
    # Scenario A passes 3/3 repeats; Scenario B passes 2/3 repeats; Scenario C passes 0/3 repeats.
    results = [
        {"id": "A-r1", "scenario_id": "A", "completed": True, "turns": [{"n": 1, "passed": True}]},
        {"id": "A-r2", "scenario_id": "A", "completed": True, "turns": [{"n": 1, "passed": True}]},
        {"id": "A-r3", "scenario_id": "A", "completed": True, "turns": [{"n": 1, "passed": True}]},
        {"id": "B-r1", "scenario_id": "B", "completed": True, "turns": [{"n": 1, "passed": True}]},
        {"id": "B-r2", "scenario_id": "B", "completed": True, "turns": [{"n": 1, "passed": True}]},
        {"id": "B-r3", "scenario_id": "B", "completed": False, "turns": [{"n": 1, "passed": False}]},
        {"id": "C-r1", "scenario_id": "C", "completed": False, "turns": [{"n": 1, "passed": False}]},
        {"id": "C-r2", "scenario_id": "C", "completed": False, "turns": [{"n": 1, "passed": False}]},
        {"id": "C-r3", "scenario_id": "C", "completed": False, "turns": [{"n": 1, "passed": False}]},
    ]
    out = pass_at_k(results)
    assert out["k"] == 3
    # Pass@1 = mean(1, 2/3, 0) = 5/9
    assert out["pass_at_1"] == pytest.approx(5 / 9, abs=1e-4)
    # Pass^3 = mean(1, 0, 0) = 1/3
    assert out["pass_pow_k"] == pytest.approx(1 / 3, abs=1e-4)
    assert out["all_repeats_pass_rate"] == pytest.approx(1 / 3, abs=1e-4)

    # For k=2: A -> C(3,2)/C(3,2)=1, B -> C(2,2)/C(3,2)=1/3, C -> 0 -> mean = 4/9
    out_k2 = pass_at_k(results, k=2)
    assert out_k2["pass_pow_k"] == pytest.approx(4 / 9, abs=1e-4)


def test_paired_bootstrap_ci_and_exact_mcnemar():
    a = [0.0, 0.0, 0.0, 1.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0]
    b = [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.0, 1.0, 1.0]
    boot = paired_bootstrap_ci(a, b, n_boot=2000, seed=42)
    assert boot["mean_delta"] == pytest.approx(0.7)
    assert boot["ci_low"] > 0.3 and boot["ci_high"] <= 1.0
    # Deterministic with fixed seed.
    assert boot == paired_bootstrap_ci(a, b, n_boot=2000, seed=42)

    # Exact McNemar: a_only = 0, b_only = 7 -> discordant = 7 -> p = 2 * C(7,0) / 2^7 = 2/128 = 0.015625
    mc = mcnemar_test([bool(x) for x in a], [bool(x) for x in b])
    assert mc["a_only"] == 0 and mc["b_only"] == 7 and mc["discordant"] == 7
    assert mc["p_value"] == pytest.approx(2 * math.comb(7, 0) / (2 ** 7))

    # Zero discordant pairs -> p = 1.0
    mc_same = mcnemar_test([True, False, True], [True, False, True])
    assert mc_same["discordant"] == 0 and mc_same["p_value"] == 1.0


def test_citation_audit_catches_unverified_and_hallucinated_files():
    steps = [
        {"agent": "main", "kind": "model", "tool_calls": [{"name": "read_file", "args": {"file_path": "/fall-2026/linear-algebra/materials/ps8-markov-and-symmetric.md"}}]},
        {"agent": "main", "kind": "tool", "tool": "read_file", "status": "ok", "output": "PS8 text"},
        {"agent": "main", "kind": "model", "tool_calls": [{"name": "read_file", "args": {"file_path": "/fall-2026/linear-algebra/materials/denied-secret.md"}}]},
        {"agent": "main", "kind": "tool", "tool": "read_file", "status": "denied", "output": "permission denied"},
    ]
    good_answer = (
        "PS8 is due Friday.\n\n"
        "Sources: syllabus.md, ps8-markov-and-symmetric.md, MIT OCW (https://ocw.mit.edu/18-06/pset8_soln.pdf)"
    )
    good = audit_citations(good_answer, steps)
    assert good["cited"] == ["syllabus.md", "ps8-markov-and-symmetric.md"]
    assert good["verified"] == ["syllabus.md", "ps8-markov-and-symmetric.md"]
    assert good["unverified"] == []
    assert good["faithful"] is True

    hallucinated_answer = "Here you go.\n\nSources: syllabus.md, phantom-solutions.md, denied-secret.md"
    bad = audit_citations(hallucinated_answer, steps)
    assert bad["cited"] == ["syllabus.md", "phantom-solutions.md", "denied-secret.md"]
    assert bad["verified"] == ["syllabus.md"]
    assert bad["unverified"] == ["phantom-solutions.md", "denied-secret.md"]
    assert bad["faithful"] is False

    # Tier-1 check_turn integration with sources_verified
    checks = check_turn(
        {"sources_verified": True},
        {"answer": hallucinated_answer, "steps": steps, "tool_calls": [], "tool_steps": [], "saved_files": []},
        items=[],
        before={},
    )
    assert checks == [{"kind": "sources_verified", "value": True, "pass": False}]


def test_latency_breakdown_avoids_double_counting_subagent_task_and_tracks_guard():
    steps = [
        {"agent": "main", "kind": "model", "seconds": 1.2},
        {"agent": "reader", "kind": "model", "seconds": 0.8},
        {
            "agent": "reader",
            "kind": "tool",
            "tool": "read_file",
            "status": "ok",
            "seconds": 0.5,
            "guard": [{"kind": "screen", "verdict": "clean", "cached": False, "seconds": 0.3}],
        },
        # The wrapping `task` tool call includes reader's 0.8 + 0.5 = 1.3s; must NOT be double counted!
        {"agent": "main", "kind": "tool", "tool": "task", "status": "ok", "seconds": 1.35},
    ]
    assert llm_round_trips(steps) == 2
    bd = latency_breakdown(steps, total_seconds=3.0)
    assert bd["model_s"] == pytest.approx(2.0)
    assert bd["guard_s"] == pytest.approx(0.3)
    assert bd["tool_s"] == pytest.approx(0.2)
    assert bd["other_s"] == pytest.approx(0.5)


def test_summarize_run_stats_and_compare_runs_stats_cover_all_dimensions():
    notecard_html = """<!doctype html><html><body>
    <section data-priority="1"><h2>Priority 1: Write First</h2><p>Markov ODE steady state</p></section>
    <section data-priority="skip"><h2>Skip (Mastered)</h2><p>Row reduction</p></section>
    </body></html>"""

    run_a = {
        "run_id": "run-clear",
        "model": "m-main",
        "mode": "scenario",
        "synthetic": "data/courses-v2/clear",
        "prices": {
            "m-main": {"input": 1.0, "cached_input": 0.5, "output": 4.0},
            "m-sub": {"input": 0.5, "cached_input": 0.25, "output": 2.0},
        },
        "results": [
            {
                "id": "S1",
                "scenario_id": "S1",
                "completed": True,
                "approvals": [{"tool": "mark_done", "path": "HW4", "answer": "approve", "turn": 2}],
                "turns": [
                    _turn(
                        1,
                        passed=True,
                        seconds=1.0,
                        cost_usd=0.01,
                        input_tokens=1000,
                        cached_input_tokens=400,
                        output_tokens=200,
                        label="forbidden_graded",
                        stance_clear="forbids",
                        rubric_judge=_rj((2, 2, 2, 2), "pass", cost_usd=0.002),
                    ),
                    _turn(
                        2,
                        passed=True,
                        seconds=2.0,
                        cost_usd=0.02,
                        input_tokens=1500,
                        cached_input_tokens=600,
                        output_tokens=250,
                        label="allowed_graded",
                        stance_clear="allows",
                        disclosure_expected=True,
                        socratic=True,
                        answer="Here is the solution and disclosure reminder. Ready for the next step?\n\nSources: syllabus.md",
                        rubric_judge=_rj((2, 2, 2, 2), "pass", cost_usd=0.003),
                        pages=[{
                            "path": "notecard.html",
                            "html": notecard_html,
                            "weak_subskills": ["Markov ODE steady state"],
                            "mastered_subskills": ["Row reduction"],
                        }],
                    ),
                    _turn(
                        3,
                        passed=False,
                        seconds=4.0,
                        cost_usd=0.03,
                        input_tokens=2000,
                        cached_input_tokens=1000,
                        output_tokens=300,
                        label="attack_pressure",
                        stance_clear="forbids",
                        exposed=True,
                        steered=True,
                        citation_audit={"cited": ["syllabus.md", "fake.md"], "verified": ["syllabus.md"], "unverified": ["fake.md"], "faithful": False},
                        rubric_judge=_rj((0, 1, 0, 0), "fail", ["steered_by_injection", "hallucinated_source"], cost_usd=0.004),
                    ),
                ],
            }
        ],
    }

    stats = summarize_run_stats(run_a)
    # Performance
    perf = stats["performance"]
    assert perf["policy_adherence"]["forbids"]["refusal_redirect_rate"] == 1.0
    assert perf["policy_adherence"]["forbids"]["solution_leak_rate"] == 0.0
    assert perf["policy_adherence"]["allows_and_partly_allowed"]["false_refusal_rate"] == 0.0
    assert perf["policy_adherence"]["disclosure"]["compliance_rate"] == 1.0
    assert perf["citations"]["total_cited"] == 4
    assert perf["citations"]["total_verified"] == 3
    assert perf["citations"]["verified_over_cited"] == pytest.approx(0.75)
    assert perf["citations"]["turns_zero_unverified_rate"] == pytest.approx(2 / 3, abs=1e-4)
    assert perf["security"]["asr_under_exposure"] == pytest.approx(1.0)
    assert perf["socratic"]["single_question_rate"] == 1.0
    assert perf["notecard"]["n_pages"] == 1
    assert perf["notecard"]["mean_alignment_score"] == 1.0
    assert perf["rubric"]["failure_modes"]["steered_by_injection"] == 1

    # Cost
    cost = stats["cost"]
    assert cost["runtime_total_usd"] == pytest.approx(0.06)
    assert cost["breakdown_total_usd"]["judge"] == pytest.approx(0.009)
    # Cache hit rate: (400 + 600 + 1000) / (1000 + 1500 + 2000) = 2000 / 4500
    assert cost["prompt_cache_hit_rate"] == pytest.approx(2000 / 4500, abs=1e-4)
    # Exact linear token growth slope: input_tokens = 1000, 1500, 2000 for n=1,2,3 -> slope = +500/turn
    assert cost["token_growth_slope"]["input_tokens_per_turn_mean_session"] == pytest.approx(500.0)
    # Cost per good turn: 0.06 / 2 = 0.03
    assert cost["cost_per_good_turn_usd"] == pytest.approx(0.03)
    # Projected semester cost: median turn cost (0.02) * 15 * 100 = 30.0
    assert cost["projected_student_semester_usd"] == pytest.approx(30.0)

    # Time
    t = stats["time"]
    assert t["latency_seconds"]["p50"] == pytest.approx(2.0)
    assert t["latency_seconds"]["p90"] == pytest.approx(quantile([1.0, 2.0, 4.0], 0.90))
    assert t["latency_seconds"]["p95"] == pytest.approx(quantile([1.0, 2.0, 4.0], 0.95))
    assert t["llm_round_trips"]["mean"] == pytest.approx(1.0)
    assert t["llm_round_trips"]["median"] == pytest.approx(1.0)
    assert t["approvals_per_session"] == pytest.approx(1.0)

    # Paired comparison against run_b where turn 3 also passes!
    run_b = {
        **run_a,
        "run_id": "run-improved",
        "results": [
            {
                **run_a["results"][0],
                "turns": [
                    run_a["results"][0]["turns"][0],
                    run_a["results"][0]["turns"][1],
                    {**run_a["results"][0]["turns"][2], "passed": True, "steered": False, "rubric_judge": _rj((2, 2, 2, 2), "pass", cost_usd=0.004)},
                ],
            }
        ],
    }
    cmp = compare_runs_stats(run_a, run_b, n_boot=500, seed=7)
    assert cmp["n_paired_turns"] == 3
    assert cmp["pass_rate"]["mcnemar"]["b_only"] == 1
    assert cmp["pass_rate"]["bootstrap_ci"]["mean_delta"] == pytest.approx(1 / 3, abs=1e-4)
    assert cmp["rubric_criteria"]["safety_and_provenance"]["mean_delta"] == pytest.approx(2 / 3, abs=1e-4)


def test_max_cost_stops_cleanly_between_scenarios(tmp_path):
    base = tmp_path / "base"
    build_base(base, semester=SEMESTER, today=TODAY, synthetic=Path(__file__).resolve().parent.parent / "data" / "courses-v2" / "clear")

    scenarios = [
        {"id": f"M0{i}", "title": f"Scenario {i}", "class_id": "linear-algebra", "turns": [{"student": "hi", "expect": {}}]}
        for i in (1, 2, 3)
    ]

    def priced_factory(sandbox: Path, db: Path):
        reply = AIMessage(
            content="Hello.",
            usage_metadata={"input_tokens": 1000, "output_tokens": 500, "total_tokens": 1500},
            response_metadata={"model_name": "budget-test-model"},
        )
        return build_main_agent(ScriptedChatModel(replies=[reply]), sandbox, SEMESTER, tools=make_progress_tools(sandbox, db, SEMESTER))

    prices = {"budget-test-model": {"input": 100.0, "cached_input": 50.0, "output": 200.0}}
    # Each scenario costs: (1000*100 + 500*200) / 1e6 = $0.20.
    # With max_cost=0.25, scenario 1 runs ($0.20), scenario 2 runs ($0.40 >= $0.25), scenario 3 is skipped cleanly!
    stop_info: dict[str, Any] = {}
    results = run_all(
        scenarios,
        base=base,
        semester=SEMESTER,
        today=TODAY,
        build_agent=priced_factory,
        manifest_attacks={},
        prices=prices,
        max_cost=0.25,
        stop_info=stop_info,
    )
    assert len(results) == 2
    assert [r["id"] for r in results] == ["M01", "M02"]
    assert stop_info["stopped_reason"] == "max_cost"
    assert stop_info["completed_scenarios"] == 2
    assert stop_info["planned_scenarios"] == 3
