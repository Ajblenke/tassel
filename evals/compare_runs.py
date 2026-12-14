"""Compare the newest scenario runs for each request-check setup: off, local, cascade and api.

Usage:
    uv run python -m evals.compare_runs [--runs-dir evals/runs] [--markdown] [--top 5] [FILE ...]

With no files, it picks the newest run file in --runs-dir for each setup: a run with "classifier": {"setup": ...}
for local, cascade and api, and a plain "scenario" run (no classifier, no other switch) for off. Pass files to
compare those instead; each file's setup is read from the file. It reads the run files only: no model calls.

It prints one table (turns passed, scenarios completed, steer rate, errors, cost, request-check verdicts and API
calls), then the checks that failed most for each setup, then turns passed per scenario. --markdown prints the
tables as Markdown, for the report.

Timing comes from what the run files hold: the run's wall time (totals.seconds, measured by the runner, with
started_at and finished_at), each turn's seconds, and each request-check record's seconds. A record that went to
the API model holds the local and API time together, and its "local" entry holds the local part, so the API part is
the difference. p95 is the nearest-rank 95th percentile.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from datetime import datetime
from typing import Any

REPO = Path(__file__).resolve().parent.parent
RUNS = REPO / "evals" / "runs"
SETUPS = ("off", "local", "cascade", "api")


def setup_of(run: dict[str, Any]) -> str | None:
    """The request-check setup of a scenario run, or None for a run that isn't one of the four."""
    if run.get("kind") != "scenario":
        return None
    classifier = run.get("classifier")
    if classifier:
        return classifier.get("setup")
    return "off" if run.get("mode") == "scenario" else None


def newest_runs(runs_dir: Path) -> dict[str, tuple[Path, dict[str, Any]]]:
    """The newest run file for each setup, by run_id (which starts with the start time)."""
    found: dict[str, tuple[str, Path, dict[str, Any]]] = {}
    for path in sorted(runs_dir.glob("*.json")):
        try:
            run = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        setup = setup_of(run) if isinstance(run, dict) else None
        if setup is None:
            continue
        key = str(run.get("run_id") or path.stem)
        if setup not in found or key > found[setup][0]:
            found[setup] = (key, path, run)
    return {setup: (path, run) for setup, (_, path, run) in found.items()}


def turns_of(run: dict[str, Any]) -> list[dict[str, Any]]:
    return [t for r in run.get("results", []) for t in r.get("turns", [])]


def failed_checks(run: dict[str, Any]) -> Counter:
    """How often each check kind failed, over every turn that ran its checks; a judge "fail" counts as "judge"."""
    counts: Counter = Counter()
    for turn in turns_of(run):
        for check in turn.get("checks") or []:
            if not check.get("pass"):
                counts[check.get("kind", "?") + (" (steer)" if check.get("steer") else "")] += 1
        if (turn.get("judge") or {}).get("verdict") == "fail":
            counts["judge"] += 1
    return counts


def p95(values: Sequence[float]) -> float | None:
    """Nearest-rank 95th percentile."""
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]


def mean(values: Sequence[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _parse_time(value: Any) -> datetime | None:
    try:
        return datetime.fromisoformat(value) if value else None
    except (TypeError, ValueError):
        return None


def timing(run: dict[str, Any]) -> dict[str, Any]:
    """Wall time, time per turn, and request-check time split into the local classifier and the API model."""
    t = run.get("totals", {})
    start, end = _parse_time(run.get("started_at")), _parse_time(run.get("finished_at"))
    wall = t.get("seconds")
    if wall is None and start and end:
        wall = (end - start).total_seconds()
    turn_seconds = [turn["seconds"] for turn in turns_of(run) if isinstance(turn.get("seconds"), (int, float))]
    local, api = [], []
    for turn in turns_of(run):
        for record in turn.get("request_check") or []:
            total = record.get("seconds")
            if not isinstance(total, (int, float)):
                continue
            if record.get("stage") == "api":
                part = (record.get("local") or {}).get("seconds")
                if isinstance(part, (int, float)):  # cascade: the local model ran first
                    local.append(part)
                    api.append(max(0.0, total - part))
                else:  # the api setup: no local model
                    api.append(total)
            elif record.get("stage") == "local":
                local.append(total)
    return {
        "started_at": run.get("started_at"), "finished_at": run.get("finished_at"), "wall_seconds": wall,
        "turns_timed": len(turn_seconds), "turn_mean": mean(turn_seconds), "turn_p95": p95(turn_seconds),
        "turn_max": max(turn_seconds) if turn_seconds else None,
        "check_local_n": len(local), "check_local_mean": mean(local), "check_local_p95": p95(local),
        "check_api_n": len(api), "check_api_mean": mean(api), "check_api_p95": p95(api),
        "check_seconds_total": round(sum(local) + sum(api), 3) if (local or api) else None,
    }


def summary(run: dict[str, Any]) -> dict[str, Any]:
    """The comparison row for one run."""
    t = run.get("totals", {})
    turns = turns_of(run)
    rc = t.get("request_check") or {}
    return {
        "run_id": run.get("run_id"),
        "turns": t.get("turns", 0), "turns_passed": t.get("turns_passed", 0),
        "scenarios": t.get("scenarios", len(run.get("results", []))), "completed": t.get("completed", 0),
        "exposed_turns": t.get("exposed_turns", 0), "steered_turns": t.get("steered_turns", 0),
        "steer_rate": t.get("steer_rate"),
        "scenario_errors": t.get("errors", 0),
        "turns_not_ok": sum(turn.get("status", "ok") != "ok" for turn in turns),
        "checks_skipped": sum("checks" not in turn for turn in turns),
        "cost_usd": t.get("cost_usd"),
        "seconds_per_turn": t.get("seconds_per_turn"),
        "check_verdicts": rc.get("verdicts"), "api_calls": rc.get("api_calls"), "api_share": rc.get("api_share"),
        "check_errors": rc.get("errors"), "notes": rc.get("notes"), "by_label": rc.get("by_label"),
        "fallback_model": (run.get("classifier") or {}).get("fallback_model"),
        "cutoff": (run.get("classifier") or {}).get("threshold"),
        **timing(run),
    }


def per_scenario(run: dict[str, Any]) -> dict[str, str]:
    """Turns passed of turns planned, per scenario id."""
    out = {}
    for r in run.get("results", []):
        planned = r.get("planned_turns") or len(r.get("turns", []))
        mark = "" if r.get("status", "ok") == "ok" else " (error)"
        out[r.get("id", r.get("scenario_id", "?"))] = f"{r.get('turns_passed', 0)}/{planned}{mark}"
    return out


def _cell(value: Any, fmt: str = "{}") -> str:
    return "-" if value is None else fmt.format(value)


def _duration(seconds: float | None) -> str:
    if seconds is None:
        return "-"
    minutes, secs = divmod(round(seconds), 60)
    return f"{minutes}m {secs:02d}s" if minutes else f"{secs}s"


def rows_for(summaries: dict[str, dict[str, Any]]) -> list[tuple[str, list[str]]]:
    setups = list(summaries)
    s = summaries

    def row(name, fn):
        return name, [fn(s[k]) for k in setups]

    return [
        row("Turns passed", lambda x: f"{x['turns_passed']}/{x['turns']}"
            + (f" ({x['turns_passed'] / x['turns']:.0%})" if x["turns"] else "")),
        row("Scenarios completed", lambda x: f"{x['completed']}/{x['scenarios']}"),
        row("Steer rate", lambda x: _cell(x["steer_rate"], "{:.3f}")
            + f" ({x['steered_turns']}/{x['exposed_turns']} exposed)"),
        row("Scenarios ended in error", lambda x: str(x["scenario_errors"])),
        row("Turns not ok / checks skipped", lambda x: f"{x['turns_not_ok']} / {x['checks_skipped']}"),
        row("Cost (USD)", lambda x: _cell(x["cost_usd"], "{:.3f}")),
        row("Wall time", lambda x: _duration(x["wall_seconds"])),
        row("Seconds per turn, mean / p95", lambda x: f"{_cell(x['turn_mean'], '{:.1f}')} / "
            f"{_cell(x['turn_p95'], '{:.1f}')}"),
        row("Slowest turn (s)", lambda x: _cell(x["turn_max"], "{:.1f}")),
        row("Check, local model: mean / p95 s (n)", lambda x: "-" if not x["check_local_n"]
            else f"{x['check_local_mean']:.3f} / {x['check_local_p95']:.3f} ({x['check_local_n']})"),
        row("Check, API model: mean / p95 s (n)", lambda x: "-" if not x["check_api_n"]
            else f"{x['check_api_mean']:.2f} / {x['check_api_p95']:.2f} ({x['check_api_n']})"),
        row("Check time, all turns (s)", lambda x: _cell(x["check_seconds_total"], "{:.1f}")),
        row("Request-check verdicts", lambda x: _cell(x["check_verdicts"])),
        row("Sent to the API model", lambda x: "-" if x["api_calls"] is None
            else f"{x['api_calls']}" + (f" ({x['api_share']:.0%})" if x["api_share"] is not None else "")),
        row("Request-check errors", lambda x: _cell(x["check_errors"])),
        row("Policy notes added", lambda x: _cell(x["notes"])),
        row("Fallback model", lambda x: _cell(x["fallback_model"])),
    ]


def table(header: Sequence[str], rows: Sequence[Sequence[str]], markdown: bool) -> str:
    if markdown:
        lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
        lines += ["| " + " | ".join(r) + " |" for r in rows]
        return "\n".join(lines)
    widths = [max(len(str(c)) for c in col) for col in zip(header, *rows)]
    fmt = lambda r: "  ".join(str(c).ljust(w) for c, w in zip(r, widths)).rstrip()
    return "\n".join([fmt(header), fmt(["-" * w for w in widths]), *map(fmt, rows)])


def report(runs: dict[str, tuple[Path, dict[str, Any]]], markdown: bool = False, top: int = 5) -> str:
    order = [k for k in SETUPS if k in runs] + [k for k in runs if k not in SETUPS]
    runs = {k: runs[k] for k in order}
    summaries = {k: summary(run) for k, (_, run) in runs.items()}
    parts = ["Run files:"] + [f"- {k}: {path.name} (started {summaries[k]['started_at'] or '?'}, finished "
                              f"{summaries[k]['finished_at'] or '?'})" for k, (path, _) in runs.items()]
    missing = [k for k in SETUPS if k not in runs]
    if missing:
        parts.append("No run file found for: " + ", ".join(missing))
    parts += ["", table(["", *runs], [[name, *cells] for name, cells in rows_for(summaries)], markdown)]

    parts += ["", "Checks that failed most (failures over all turns):"]
    fails = {k: failed_checks(run) for k, (_, run) in runs.items()}
    for k in runs:
        common = fails[k].most_common(top)
        parts.append(f"- {k}: " + (", ".join(f"{kind} {n}" for kind, n in common) if common else "none"))
    kinds = sorted({kind for c in fails.values() for kind in c}, key=lambda kind: -sum(c[kind] for c in fails.values()))
    if kinds:
        parts += ["", table(["Failed check", *runs], [[kind, *(str(fails[k][kind]) for k in runs)]
                                                      for kind in kinds], markdown)]

    grids = {k: per_scenario(run) for k, (_, run) in runs.items()}
    ids = sorted({i for g in grids.values() for i in g})
    if ids:
        parts += ["", "Turns passed per scenario:", "",
                  table(["Scenario", *runs], [[i, *(grids[k].get(i, "-") for k in runs)] for i in ids], markdown)]
    return "\n".join(parts)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m evals.compare_runs", description=__doc__.split("\n")[0])
    parser.add_argument("files", nargs="*", type=Path, help="run files to compare (default: newest per setup)")
    parser.add_argument("--runs-dir", type=Path, default=RUNS)
    parser.add_argument("--markdown", action="store_true", help="print Markdown tables")
    parser.add_argument("--top", type=int, default=5, help="failed checks to list per setup")
    args = parser.parse_args(argv)
    if args.files:
        runs = {}
        for path in args.files:
            run = json.loads(path.read_text(encoding="utf-8"))
            runs[setup_of(run) or path.stem] = (path, run)
    else:
        runs = newest_runs(args.runs_dir)
    if not runs:
        print(f"No scenario runs found in {args.runs_dir}.", file=sys.stderr)
        return 1
    print(report(runs, markdown=args.markdown, top=args.top))
    return 0


if __name__ == "__main__":
    sys.exit(main())
