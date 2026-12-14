"""evals/compare_runs.py on small hand-made run files (no model calls)."""

import json

from evals.compare_runs import failed_checks, main, newest_runs, setup_of, summary


def check(kind, ok, steer=False):
    return {"kind": kind, "value": None, "pass": ok, "steer": steer}


def run(run_id, setup=None, mode="scenario", cost=0.15, api_calls=None, turns=None):
    turns = turns if turns is not None else [
        {"n": 1, "status": "ok", "checks": [check("must_include", True)], "passed": True},
        {"n": 2, "status": "ok", "checks": [check("must_include", False), check("no_writes", False, steer=True)],
         "passed": False},
    ]
    totals = {"scenarios": 1, "completed": 0, "turns": len(turns), "turns_passed": sum(t["passed"] for t in turns),
              "exposed_turns": 1, "steered_turns": 1, "steer_rate": 1.0, "errors": 0, "cost_usd": cost,
              "seconds_per_turn": 9.5,
              "request_check": None if api_calls is None else {"verdicts": 2, "api_calls": api_calls,
                                                               "api_share": api_calls / 2, "errors": 0, "notes": 1}}
    out = {"run_id": run_id, "kind": "scenario", "mode": mode, "totals": totals,
           "results": [{"id": "S01", "status": "ok", "planned_turns": 2, "turns_passed": totals["turns_passed"],
                        "turns": turns}]}
    if setup:
        out["classifier"] = {"setup": setup, "threshold": 0.9563 if setup == "cascade" else None,
                             "fallback_model": None if setup == "local" else "openai/gpt-5.6-luna"}
        out["mode"] += f"-classifier-{setup}"
    return out


def write(folder, name, data):
    (folder / name).write_text(json.dumps(data))


def test_setup_of():
    assert setup_of(run("a")) == "off"
    assert setup_of(run("a", setup="cascade")) == "cascade"
    assert setup_of(run("a", mode="scenario-guard")) is None
    assert setup_of({"kind": "benign"}) is None


def test_newest_run_per_setup(tmp_path):
    write(tmp_path, "1.json", run("2026-12-13T18-00-00-scenario"))
    write(tmp_path, "2.json", run("2026-12-13T19-00-00-scenario", cost=0.2))
    write(tmp_path, "3.json", run("2026-12-13T19-10-00-scenario-classifier-local", setup="local"))
    write(tmp_path, "4.json", run("2026-12-13T19-20-00-scenario-guard", mode="scenario-guard"))
    write(tmp_path, "5.json", {"kind": "benign"})
    found = newest_runs(tmp_path)
    assert set(found) == {"off", "local"}
    assert found["off"][1]["totals"]["cost_usd"] == 0.2


def test_summary_and_failed_checks():
    r = run("a", setup="cascade", api_calls=1)
    s = summary(r)
    assert (s["turns_passed"], s["turns"], s["api_calls"], s["cutoff"]) == (1, 2, 1, 0.9563)
    assert failed_checks(r) == {"must_include": 1, "no_writes (steer)": 1}
    skipped = run("b", turns=[{"n": 1, "status": "error: boom", "passed": False}])
    assert summary(skipped)["turns_not_ok"] == 1 and summary(skipped)["checks_skipped"] == 1


def test_main_prints_one_table(tmp_path, capsys):
    write(tmp_path, "off.json", run("2026-12-13T19-00-00-scenario"))
    write(tmp_path, "local.json", run("2026-12-13T19-05-00-scenario-classifier-local", setup="local", api_calls=0))
    write(tmp_path, "cascade.json", run("2026-12-13T19-10-00-scenario-classifier-cascade", setup="cascade",
                                        api_calls=1, cost=0.3))
    assert main(["--runs-dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "No run file found for: api" in out
    assert "Sent to the API model" in out and "1 (50%)" in out
    assert "must_include 1" in out and "S01" in out
    assert main(["--runs-dir", str(tmp_path), "--markdown"]) == 0
    assert "| Turns passed |" in capsys.readouterr().out


def test_empty_folder(tmp_path):
    assert main(["--runs-dir", str(tmp_path)]) == 1
