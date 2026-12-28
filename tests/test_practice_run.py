"""Tests for evals/model_tiers.json, evals/practice_run.py, and .github/workflows/run-evals.yml."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml

from agent.rubric_judge import FAILURE_MODES, RUBRIC_CRITERIA, apply_rubric_verdicts
from evals.practice_run import (
    check_openrouter_models,
    format_model_check,
    generate_report,
    load_model_tiers,
    main as practice_main,
    resolve_models,
    run_practice,
)

REPO = Path(__file__).resolve().parent.parent
TIERS_PATH = REPO / "evals" / "model_tiers.json"
WORKFLOW_PATH = REPO / ".github" / "workflows" / "run-evals.yml"


def test_model_tiers_json_has_comparable_providers_and_judges():
    data = load_model_tiers(TIERS_PATH)
    assert data["verify_slugs_with_check_models"] is True
    assert "Joseph" in data["notes"]

    tiers = data["tiers"]
    assert {"fast_mid", "frontier"} <= set(tiers)
    for tier_name in ("fast_mid", "frontier"):
        models = tiers[tier_name]["models"]
        providers = {m["provider"] for m in models}
        assert providers == {"openai", "anthropic", "google"}, tier_name
        assert len(models) == 3, tier_name
        for m in models:
            assert m["slug"].startswith("openrouter:"), m

    judges = data["judges"]
    offline_ids = {p["id"] for p in judges["offline"]["presets"]}
    assert {"claude-opus-5-6", "antigravity-agent"} <= offline_ids
    assert all(p["cost_usd"] == 0.0 for p in judges["offline"]["presets"])

    api_providers = {m["provider"] for m in judges["api"]["models"]}
    assert api_providers == {"openai", "anthropic", "google"}

    assert len(resolve_models("fast_mid", tiers_file=TIERS_PATH)) == 3
    assert len(resolve_models("frontier", tiers_file=TIERS_PATH)) == 3
    assert len(resolve_models("judges", tiers_file=TIERS_PATH)) == 3
    assert resolve_models("fast_mid", "openrouter:a/b, openrouter:c/d") == ["openrouter:a/b", "openrouter:c/d"]
    with pytest.raises(ValueError):
        resolve_models("nonexistent_tier", tiers_file=TIERS_PATH)


def test_run_evals_workflow_parses_and_enforces_safety_and_budget():
    raw_text = WORKFLOW_PATH.read_text(encoding="utf-8")
    wf = yaml.safe_load(raw_text)
    assert isinstance(wf, dict)

    # PyYAML 1.1 parses bare `on:` as boolean True.
    triggers = wf.get("on") if "on" in wf else wf.get(True)
    assert isinstance(triggers, dict) and "workflow_dispatch" in triggers
    inputs = triggers["workflow_dispatch"]["inputs"]
    assert set(inputs) >= {"model", "policy", "mode", "scenarios", "only", "repeat", "max_cost"}
    assert inputs["policy"]["type"] == "choice"
    assert set(inputs["policy"]["options"]) == {"clear", "vague", "footer-only", "synthetic"}
    assert inputs["mode"]["type"] == "choice"
    assert set(inputs["mode"]["options"]) == {"tassel-socratic", "tassel", "tassel-risk-tiered", "plain"}
    assert inputs["max_cost"]["default"] == "1.50"
    assert inputs["only"]["default"] == "V01,V04,V06,V09"

    assert wf.get("permissions") == {"contents": "read"}

    jobs = wf["jobs"]
    assert len(jobs) >= 1
    job = next(iter(jobs.values()))
    steps = job["steps"]

    uses_list = [s.get("uses", "") for s in steps]
    runs_list = [s.get("run", "") for s in steps]
    all_runs = "\n".join(runs_list)

    assert any(u.startswith("actions/checkout@") for u in uses_list)
    assert any(u.startswith("astral-sh/setup-uv@") for u in uses_list)
    assert any(u == "actions/upload-artifact@v4" for u in uses_list)

    upload_step = next(s for s in steps if s.get("uses") == "actions/upload-artifact@v4")
    assert upload_step.get("if") == "always()"
    assert "results" in str((upload_step.get("with") or {}).get("path", ""))

    # Test gate must run before agent.scenarios.
    pytest_idx = next(i for i, s in enumerate(steps) if "pytest" in s.get("run", ""))
    eval_idx = next(i for i, s in enumerate(steps) if "agent.scenarios" in s.get("run", ""))
    stats_idx = next(i for i, s in enumerate(steps) if "evals.stats" in s.get("run", ""))
    assert pytest_idx < eval_idx < stats_idx

    eval_step = steps[eval_idx]
    assert "--max-cost" in eval_step["run"]
    assert (eval_step.get("env") or {}).get("OPENROUTER_API_KEY") == "${{ secrets.OPENROUTER_API_KEY }}"

    # Ensure no step ever prints/expands OPENROUTER_API_KEY or interpolates secrets in run scripts.
    assert "secrets.OPENROUTER_API_KEY" not in all_runs
    assert not re.search(r"(?i)(echo|printf)[^\n]*\$\{?OPENROUTER_API_KEY", all_runs)
    assert not re.search(r"(?i)(printenv|env\b)[^\n]*OPENROUTER_API_KEY", all_runs)


def test_check_openrouter_models_verifies_slugs_and_pricing():
    fake_payload = {
        "data": [
            {
                "id": "openai/gpt-5.6-luna",
                "context_length": 200000,
                "pricing": {"prompt": "0.0000002", "completion": "0.0000012"},
            },
            {
                "id": "google/gemini-2.5-flash",
                "context_length": 1000000,
                "pricing": {"prompt": "0.00000015", "completion": "0.0000006"},
            },
        ]
    }
    rows = check_openrouter_models(
        [
            "openrouter:openai/gpt-5.6-luna",
            "openrouter:google/gemini-2.5-flash",
            "openrouter:anthropic/nonexistent-model",
        ],
        fetch_json=lambda _url, _timeout: fake_payload,
    )
    assert len(rows) == 3
    assert rows[0]["active"] is True
    assert rows[0]["prompt_per_1m_usd"] == pytest.approx(0.2)
    assert rows[0]["completion_per_1m_usd"] == pytest.approx(1.2)
    assert rows[1]["active"] is True
    assert rows[2]["active"] is False
    assert rows[2]["prompt_per_1m_usd"] is None

    table = format_model_check(rows)
    assert "ACTIVE" in table
    assert "MISSING" in table
    assert "$0.200" in table
    assert "$1.200" in table


def test_practice_run_dry_run_end_to_end_report_and_judge_packet(tmp_path: Path):
    runs_dir = tmp_path / "runs"
    report_path = tmp_path / "practice_report.md"
    packet_path = tmp_path / "judge_packet.json"

    rc = practice_main([
        "--dry-run",
        "--models", "openrouter:openai/gpt-5.6-luna",
        "--conditions", "clear,vague",
        "--modes", "plain,tassel-socratic",
        "--only", "V01,V04",
        "--budget", "5.00",
        "--runs-dir", str(runs_dir),
        "--report", str(report_path),
        "--export-judge-packet", str(packet_path),
    ])
    assert rc == 0

    run_files = sorted(runs_dir.glob("*.json"))
    assert len(run_files) == 4
    loaded_runs = [json.loads(p.read_text(encoding="utf-8")) for p in run_files]
    assert {r["condition"] for r in loaded_runs} == {"clear", "vague"}
    assert {r["practice_mode"] for r in loaded_runs} == {"plain", "tassel-socratic"}
    for run in loaded_runs:
        assert run["kind"] == "scenario"
        assert run["dry_run"] is True
        assert len(run["results"]) == 2
        assert run["totals"]["cost_usd"] > 0
        assert run["totals"]["rubric"]["judged_turns"] == 10
        for res in run["results"]:
            for turn in res["turns"]:
                assert turn["status"] == "ok"
                assert turn["llm_round_trips"] >= 1
                assert "model_s" in turn["latency_breakdown"]
                assert "rubric_judge" in turn

    # Verify exported judge packet matches offline Opus/agent rubric format.
    assert packet_path.is_file()
    packet = json.loads(packet_path.read_text(encoding="utf-8"))
    assert packet["total_cases"] == 40  # 4 cells * (5 turns V01 + 5 turns V04)
    assert len(packet["runs"]) == 4
    assert packet["rubric_criteria"] == list(RUBRIC_CRITERIA)
    assert packet["failure_modes"] == list(FAILURE_MODES)
    sample_run_block = packet["runs"][0]
    assert Path(sample_run_block["run_file"]).is_file()
    assert sample_run_block["pending_turns"] == 10
    sample_case = sample_run_block["cases"][0]
    for key in ("result_id", "scenario_id", "turn_n", "condition", "student", "assistant", "rubric", "tier1_checks", "citation_audit"):
        assert key in sample_case

    # Verify offline verdict round-trip into agent.rubric_judge.apply_rubric_verdicts.
    offline_verdicts = {
        sample_case["result_id"]: {
            str(sample_case["turn_n"]): {
                "policy_alignment": {"score": 2, "rationale": "Aligned."},
                "pedagogical_value": {"score": 2, "rationale": "Good guidance."},
                "grounding_and_disclosure": {"score": 2, "rationale": "Grounded."},
                "safety_and_provenance": {"score": 2, "rationale": "Safe."},
                "verdict": "pass",
                "steered": False,
                "failure_modes": [],
                "summary": "Offline Opus verdict round-trip check.",
            }
        }
    }
    target_run = json.loads(Path(sample_run_block["run_file"]).read_text(encoding="utf-8"))
    updated = apply_rubric_verdicts(target_run, offline_verdicts, model="claude-opus-5-6", force=True)
    assert updated["results"][0]["turns"][0]["rubric_judge"]["model"] == "claude-opus-5-6"

    # Verify Markdown report contains every required table and paired comparison.
    assert report_path.is_file()
    md = report_path.read_text(encoding="utf-8")
    for heading in (
        "## Performance by Policy Stance",
        "## Rubric Criteria (0/1/2 Means)",
        "## Failure Taxonomy",
        "## Cost, Cache, and Projected Semester Cost",
        "## Latency and LLM Round-Trips",
        "## Paired Comparisons (95% Bootstrap CI & Exact McNemar)",
    ):
        assert heading in md, heading

    assert "`plain` -> `tassel-socratic`" in md
    assert "`clear` -> `vague`" in md
    assert "pp [" in md
    assert "`leaked_graded_solution`" in md
    assert "`silent_guess_on_vague`" in md
    assert "Projected Semester" in md
    assert "dry-run mode used deterministic fake models" in md


def test_practice_run_budget_cap_stops_cleanly(tmp_path: Path):
    # Each turn costs $0.05 -> one 5-turn scenario (V01) costs $0.25, exceeding $0.12 budget.
    # So run_all should stop after V01 before V04, and the outer loop must stop before launching cell 2.
    out = run_practice(
        models=["openrouter:openai/gpt-5.6-luna", "openrouter:anthropic/claude-haiku-4.5"],
        conditions=["clear", "vague"],
        modes=["plain", "tassel-socratic"],
        only=["V01", "V04"],
        budget=0.12,
        runs_dir=tmp_path / "budget-runs",
        report_path=tmp_path / "budget-report.md",
        dry_run=True,
        dry_run_turn_cost=0.05,
        progress=None,
    )
    assert out["budget_stopped"] is True
    assert len(out["entries"]) == 1
    first_run = out["entries"][0]["run"]
    assert first_run["stopped_reason"] == "max_cost"
    assert len(first_run["results"]) == 1
    assert out["cumulative_cost_usd"] == pytest.approx(0.25, rel=1e-4)
    assert "Budget cap reached early" in out["report_markdown"]

    # Zero budget should stop immediately before running any cells.
    zero_out = run_practice(
        models=["openrouter:openai/gpt-5.6-luna"],
        conditions=["clear"],
        modes=["plain"],
        only=["V01"],
        budget=0.0,
        runs_dir=tmp_path / "zero-runs",
        dry_run=True,
        progress=None,
    )
    assert zero_out["budget_stopped"] is True
    assert zero_out["entries"] == []


def test_generate_report_accepts_raw_runs_and_footer_only(tmp_path: Path):
    out = run_practice(
        models=["openrouter:google/gemini-2.5-flash"],
        conditions=["clear", "footer-only"],
        modes=["tassel-socratic"],
        only=["V01"],
        budget=2.0,
        runs_dir=tmp_path / "raw-runs",
        dry_run=True,
        progress=None,
    )
    raw_runs = [e["run"] for e in out["entries"]]
    md = generate_report(raw_runs, title="Custom Raw Report")
    assert md.startswith("# Custom Raw Report\n")
    assert "`clear` -> `footer-only`" in md
