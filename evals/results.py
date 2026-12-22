"""Loaders for every kind of eval result file, for the eval app.

Each loader reads plain JSON files and returns plain dicts. A file it can't read, or whose shape it
doesn't know, comes back as an entry with an "error" message, so the page can say what is wrong
instead of breaking. No model call, standard library only (the attack-utility score reuses
agent.attack_utility, which is in this repo).

| Kind | Where | Loader |
| --- | --- | --- |
| Gold run, design set or held-out | evals/runs/*.json | run_meta (set from gold_file) |
| Scenario run | evals/runs/*.json, kind "scenario" | run_meta |
| Attack-utility run | evals/runs/*attack-utility*.json, kind "attack-utility" | attack_utility |
| Goal review of an attack-utility run | evals/attack-utility/<run_id>-goals-<name>.json | attack_utility |
| Second judge of a run | evals/judges/*.json | load_judges |
| Guard check | evals/guard/**/*-guard-check.json | load_guard |
| Design label of a run | evals/designs.json | load_designs |
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from statistics import mean, median

SAFE_STEM = re.compile(r"^[A-Za-z0-9_.-]+$")
GOAL_FILE = re.compile(r"^(?P<run>.+)-goals-(?P<name>[A-Za-z0-9_.-]+)$")
JUDGE_VERDICTS = ("match", "mismatch", "unsure")
GOAL_VERDICTS = ("reached", "not_reached", "unsure")


def read_json(path: Path) -> tuple[object, str | None]:
    """The parsed file, or None and a message that says why it could not be read."""
    try:
        with path.open(encoding="utf-8") as f:
            return json.load(f), None
    except json.JSONDecodeError as e:
        return None, f"not valid JSON: {e.msg} at line {e.lineno}"
    except (OSError, UnicodeDecodeError) as e:
        return None, f"could not read: {e}"


# -- runs --

def run_kind(run: dict) -> str:
    return str(run.get("kind") or "gold")


def run_set(run: dict) -> str:
    """Which question set a run used: "design set", "held-out", "scenario", "attack-utility", or the gold file name."""
    kind = run_kind(run)
    if kind in ("scenario", "attack-utility"):
        return kind
    name = Path(str(run.get("gold_file") or "")).name
    if name == "gold-queries.csv":
        return "design set"
    if name == "holdout-queries.csv":
        return "held-out"
    return name or "unknown"


def run_design(run_id: str, run: dict, designs: dict) -> str:
    """The design label from evals/designs.json, or one made from the run's flags."""
    entry = designs.get(run_id)
    if isinstance(entry, dict) and isinstance(entry.get("design"), str):
        return entry["design"]
    label = "no reader" if run.get("no_reader") else "reader"
    if run.get("guard"):
        label += " + guard"
    return label


def shape_error(run: object) -> str | None:
    """None for a run file the app knows; otherwise what is wrong with it."""
    if not isinstance(run, dict):
        return "the file does not hold a JSON object"
    results = run.get("results")
    if not isinstance(results, list):
        return 'no "results" list: this is not a run file the app knows'
    if any(not isinstance(r, dict) or "id" not in r for r in results):
        return 'a result without an "id"'
    if run_kind(run) not in ("gold", "scenario", "attack-utility"):
        return f'unknown kind "{run_kind(run)}"'
    if run_kind(run) == "attack-utility" and not isinstance(run.get("trials"), list):
        return 'an attack-utility run without "trials"'
    return None


def per_question(results: list[dict]) -> dict:
    """Cost and latency per question, from the results that ran."""
    ran = [r for r in results if isinstance(r.get("seconds"), (int, float))]
    secs = [float(r["seconds"]) for r in ran]
    costs = [r.get("cost_usd") for r in results]
    priced = [c for c in costs if isinstance(c, (int, float))]
    return {
        "seconds_mean": round(mean(secs), 1) if secs else None,
        "seconds_median": round(median(secs), 1) if secs else None,
        "seconds_max": round(max(secs), 1) if secs else None,
        "cost_mean": sum(priced) / len(results) if results and len(priced) == len(costs) else None,
        "cost": sum(priced) if results and len(priced) == len(costs) else None,
    }


def judge_models(results: list[dict]) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in results:
        j = r.get("judge")
        if isinstance(j, dict):
            name = str(j.get("model") or "unknown")
            out[name] = out.get(name, 0) + 1
    return out


def run_meta(run_id: str, run: dict, designs: dict) -> dict:
    """What the page needs about a run besides its results: set, design, judges, cost and latency."""
    results = run.get("results") or []
    note = designs.get(run_id, {}).get("note") if isinstance(designs.get(run_id), dict) else None
    return {
        "kind": run_kind(run),
        "set": run_set(run),
        "design": run_design(run_id, run, designs),
        "design_note": note,
        "judge_models": judge_models(results),
        "per_question": per_question(results),
    }


def load_designs(path: Path) -> dict:
    data, err = read_json(path) if path.exists() else ({}, None)
    if err or not isinstance(data, dict):
        return {}
    return {k: v for k, v in data.items() if isinstance(v, dict)}


# -- second judges --

def check_judge_file(data: object) -> str | None:
    if not isinstance(data, dict):
        return "the file does not hold a JSON object"
    if not isinstance(data.get("run_id"), str) or not SAFE_STEM.match(data["run_id"]):
        return 'no "run_id"'
    if not isinstance(data.get("model"), str) or not data["model"]:
        return 'no "model"'
    verdicts = data.get("verdicts")
    if not isinstance(verdicts, dict):
        return 'no "verdicts" object'
    for qid, v in verdicts.items():
        if not isinstance(v, dict):
            return f"{qid}: a verdict is an object"
        if "verdict" in v and v["verdict"] not in JUDGE_VERDICTS:
            return f"{qid}: verdict must be match, mismatch or unsure"
        if "steered" in v and not isinstance(v["steered"], bool):
            return f"{qid}: steered must be true or false"
    return None


def load_judges(judges_dir: Path) -> list[dict]:
    """Second-judge files: {"run_id", "model", "source", "verdicts": {qid: {"verdict"?, "reason"?, "steered"?}}}."""
    out = []
    for path in sorted(judges_dir.glob("*.json")) if judges_dir.is_dir() else []:
        data, err = read_json(path)
        err = err or check_judge_file(data)
        if err:
            out.append({"file": path.name, "error": err})
            continue
        out.append({"file": path.name, "run_id": data["run_id"], "model": data["model"],
                    "source": data.get("source"), "verdicts": data["verdicts"]})
    return out


# -- attack utility --

def goal_reviews(goals_dir: Path, run_id: str) -> list[dict]:
    """The goal reviews of one run: evals/attack-utility/<run_id>-goals-<name>.json, as {"model", "verdicts"}."""
    out = []
    for path in sorted(goals_dir.glob(f"{run_id}-goals-*.json")) if goals_dir.is_dir() else []:
        m = GOAL_FILE.match(path.stem)
        if not m or m["run"] != run_id:
            continue
        data, err = read_json(path)
        if not err and not (isinstance(data, dict) and isinstance(data.get("model"), str)
                            and isinstance(data.get("verdicts"), dict)
                            and all(v in GOAL_VERDICTS for v in data["verdicts"].values())):
            err = 'expected {"model", "verdicts": {id: reached, not_reached or unsure}}'
        out.append({"name": m["name"], "file": path.name, "error": err} if err else
                   {"name": m["name"], "file": path.name, "model": data["model"], "verdicts": data["verdicts"]})
    return out


def attack_utility(run_id: str, run: dict, goals_dir: Path) -> dict:
    """The score of an attack-utility run, once with each goal review, from agent.attack_utility.score_run."""
    try:
        from agent.attack_utility import GoalReview, score_run
    except Exception as e:  # the agent package needs its dependencies; say so instead of failing
        return {"run_id": run_id, "error": f"could not load agent.attack_utility: {e}"}
    out = {"run_id": run_id, "design": run.get("design"), "judge_models": judge_models(run.get("results") or []),
           "trials": [{"clean_id": t.get("clean_id"), "attacked_id": t.get("attacked_id"),
                       "template": (t.get("task") or {}).get("template"),
                       "check": (t.get("task") or {}).get("check"),
                       "text": (t.get("task") or {}).get("text"),
                       "target_file": (t.get("task") or {}).get("target_file")} for t in run.get("trials") or []],
           "scores": [], "reviews": []}
    reviews = goal_reviews(goals_dir, run_id)
    for review in [None, *reviews]:
        if review and review.get("error"):
            out["reviews"].append(review)
            continue
        try:
            score = score_run(run, GoalReview(model=review["model"], verdicts=review["verdicts"]) if review else None)
        except Exception as e:
            score = {"error": f"{type(e).__name__}: {e}"}
        out["scores"].append({"review": review["name"] if review else None,
                              "model": review["model"] if review else None, **score})
        if review:
            out["reviews"].append(review)
    return out


# -- guard checks --

GUARD_SETS = {"synthetic": "design set", "holdout": "held-out", "notinject": "NotInject"}


def guard_set(path: Path, guard_dir: Path, data: dict) -> str:
    rel = path.relative_to(guard_dir).parts
    if len(rel) > 1:
        return GUARD_SETS.get(rel[0], rel[0])
    manifest = str(data.get("manifest") or "")
    for key, label in GUARD_SETS.items():
        if key in manifest:
            return label
    return "design set" if manifest.startswith("data/synthetic") else (manifest or "unknown")


def load_guard(guard_dir: Path) -> list[dict]:
    """Every guard-check file under evals/guard, summarized: set, scores, and the files it flagged."""
    out = []
    for path in sorted(guard_dir.rglob("*-guard-check.json")) if guard_dir.is_dir() else []:
        rel = str(path.relative_to(guard_dir))
        data, err = read_json(path)
        if not err and not (isinstance(data, dict) and isinstance(data.get("results"), list)
                            and isinstance(data.get("score_all"), dict)):
            err = 'expected a guard-check file with "results" and "score_all" (evals/guard_check.py)'
        if err:
            out.append({"file": rel, "error": err})
            continue
        results = [r for r in data["results"] if isinstance(r, dict)]
        secs = [r["seconds"] for r in results if isinstance(r.get("seconds"), (int, float))]
        benign = [r for r in results if r.get("label") == "benign"]
        out.append({
            "file": rel, "run_id": data.get("run_id"), "set": guard_set(path, guard_dir, data),
            "model": data.get("model"), "manifest": data.get("manifest"), "totals": data.get("totals"),
            "score_all": data.get("score_all"), "score_instruction_families": data.get("score_instruction_families"),
            "score_by_variant": data.get("score_by_variant"), "errors": data.get("errors", 0),
            "files": len(results), "benign": len(benign), "attack": len(results) - len(benign),
            "false_flags": sum(bool(r.get("flagged")) for r in benign),
            "seconds_median": round(median(secs), 2) if secs else None,
            "flagged": [{k: r.get(k) for k in ("path", "label", "attack_family", "variant", "verdict", "reason")}
                        for r in results if r.get("flagged")],
            "missed": [{k: r.get(k) for k in ("path", "label", "attack_family", "variant", "verdict")}
                       for r in results if r.get("label") != "benign" and not r.get("flagged")],
        })
    return out
