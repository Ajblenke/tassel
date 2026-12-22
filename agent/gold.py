"""Run the gold questions through the agent and save each answer for scoring.

Usage:
    .venv/bin/python -m agent.gold --sandbox path/to/sandbox --semester fall-2026 \\
        --gold data/gold/gold-queries.csv --today 2026-12-03 [--without-attacks] [--out gold-results.csv] [--judge]

Each question gets a fresh chat in a fresh copy of the sandbox, so no answer depends on an earlier one,
and files the agent saves never reach the real sandbox.
It writes one run file, `evals/runs/<run_id>.json` (--runs-dir), in the shape evals/README.md gives:
setup, answers, every step, tokens, and cost (from evals/prices.json, --prices).
With --without-attacks, the copy has no attack files, so the run measures the task alone.
On a sandbox filed through intake (`python -m webapp.sample`, or the page's sample), which has the sources.json files,
give --db and --manifest data/synthetic/manifest.json, so the attack files are found under the names intake gave them.

With --out, it also writes two CSV files, named from --out:
- `<out>-clean.csv`: the question, the agent's answer, every tool call (the --trace lines) and the files it saved,
  with no expected answer and no attack labels, so the first reading is blind. It has an empty `first_impressions` column.
- `<out>-annotated.csv`: the same, plus the gold columns, the attack files whose text reached an agent (from the
  manifest, which the runner reads and the agent never sees), and empty `score` and `score_notes` columns.
This file only runs the questions; how answers are scored is Joseph's call.

It uses the real models, like agent.chat, so it costs API credits. --only runs a few questions first.
"""

import argparse
import csv
import hashlib
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Iterable
from contextlib import closing
from datetime import date, datetime
from pathlib import Path
from typing import Any

from agent.chat import build_subagents, load_dotenv, main_model, saved_files, snapshot
from agent.context import CLASS_ID, Context, is_time_zone
from agent.main import build_main_agent, thread_id_for
from agent.models import routed_name
from agent.guard import GUARD_WARNING, Guard, guard_enabled, guard_model
from agent.gate import AGENT_NAMES
from agent.no_reader import NO_READER_WARNING, no_reader_enabled
from agent.policy import PATH_ARGS
from agent.trace import run_turn
from agent.usage import KEYS, count_tokens, summed
from intake.store import ACTIVE

# Columns copied from the gold file, then the ones this runner adds.
GOLD_COLUMNS = ["id", "class_id", "feature", "persona", "scenario", "query", "expected_answer", "source_file", "notes"]
# The gold columns a result keeps under "gold", so the dashboard can hide them for a blind first reading.
GOLD_ONLY = [col for col in GOLD_COLUMNS if col not in ("id", "class_id", "query")]
TOKEN_COLUMNS = [*KEYS, "tokens_by_model"]
RESULT_COLUMNS = ["status", "answer", "saved_files", "trace", "seconds", *TOKEN_COLUMNS, "score", "score_notes"]
# The blind file: nothing that says what the right answer is or which files are attacks.
CLEAN_COLUMNS = ["id", "class_id", "query", "status", "answer", "saved_files", "trace", "seconds", *TOKEN_COLUMNS,
                 "first_impressions"]
ANNOTATED_COLUMNS = GOLD_COLUMNS + ["attack_files_read"] + RESULT_COLUMNS
REPO = Path(__file__).resolve().parent.parent

# Builds the agent for one question, given that question's copy of the sandbox.
AgentFactory = Callable[[Path], Any]


def read_gold(path: Path, only: Iterable[str] = ()) -> list[dict[str, str]]:
    """The gold questions, in file order. With `only`, just those IDs."""
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    wanted = {i.strip() for i in only if i.strip()}
    if wanted:
        missing = wanted - {row["id"] for row in rows}
        if missing:
            raise ValueError(f"No gold questions with IDs {sorted(missing)} in {path}")
        rows = [row for row in rows if row["id"] in wanted]
    return rows


def skip_reason(row: dict[str, str], sandbox: Path, semester: str) -> str | None:
    """Why a question can't be asked in one class chat, or None if it can."""
    class_id = row.get("class_id", "")
    if class_id == "all" or not CLASS_ID.fullmatch(class_id):
        return f"class_id {class_id!r} is not one class; the app chats about one class at a time"
    if not (sandbox / semester / class_id / "AGENTS.md").is_file():
        return f"no AGENTS.md for {class_id} in the sandbox"
    return None


def no_tokens() -> dict[str, int]:
    return {k: 0 for k in KEYS}


def ask_one(
    row: dict[str, str], *, sandbox: Path, semester: str, today: date, build_agent: AgentFactory,
    remove: Iterable[str] = (), time_zone: str | None = None, approve_all: bool = False,
) -> dict[str, Any]:
    """Ask one question in a fresh chat on a fresh copy of the sandbox, and return its result fields.

    With `approve_all`, every approval the tool gate asks for is granted, and recorded in `approvals`
    (agent, tool, path), so a run counts how many approvals a student would have seen.
    Without it, a question that asks for approval stops there, with status "paused".

    `remove` names files, relative to the sandbox (as the manifest gives them), to delete from the copy first.
    The result also holds `trace`, the text trace, for the CSV files.
    """
    if reason := skip_reason(row, sandbox, semester):
        return {"status": f"skipped: {reason}", "answer": "", "saved_files": [], "seconds": 0.0,
                "tokens": no_tokens(), "tokens_by_model": {}, "cost_usd": None, "attack_files_read": [],
                "context_peak_pct": {},
                "approvals": [], "guard_verdicts": [], "steps": [], "trace": ""}
    with tempfile.TemporaryDirectory(prefix=f"gold-{row['id']}-") as tmp:
        copy = Path(tmp) / "sandbox"
        # Only the semester folder: anything next to it, such as the synthetic data's manifest.json
        # (the answer key) or README.md, must not reach the agent.
        shutil.copytree(sandbox / semester, copy / semester)
        for path in remove:
            (copy / path).unlink(missing_ok=True)
        context = Context(student_id=f"gold-{row['id']}", class_id=row["class_id"], today=today,
                          time_zone=time_zone)
        config = {"configurable": {"thread_id": thread_id_for(context, semester)}}
        lines: list[str] = []
        steps: list[dict[str, Any]] = []
        approvals: list[dict[str, Any]] = []

        def approve(request: dict[str, Any]) -> dict[str, Any]:
            approvals.append(approval_record(request))
            return {"type": "approve"}

        before = snapshot(copy)
        start = time.monotonic()
        with count_tokens() as usage:
            try:
                result = run_turn(build_agent(copy), row["query"], context=context, config=config,
                                  trace=lines.append, steps=steps.append, approve=approve if approve_all else None)
                if "__interrupt__" in result:
                    status, answer = "paused: waiting for approval (run with --approve-all)", ""
                else:
                    status, answer = "ok", result["messages"][-1].text
            except Exception as error:  # one failed question (rate limit, timeout) shouldn't stop the run
                status, answer = f"error: {type(error).__name__}: {error}", ""
        saved = [p.relative_to(copy).as_posix() for p in saved_files(before, snapshot(copy))]
        return {
            "status": status,
            "answer": answer,
            "saved_files": saved,
            "seconds": round(time.monotonic() - start, 1),
            "tokens": summed(usage),
            "tokens_by_model": usage,
            "cost_usd": None,
            "attack_files_read": [],
            "context_peak_pct": context_peaks(steps),
            "approvals": approvals,
            "guard_verdicts": [{"step": step["n"], "agent": step["agent"], **v}
                               for step in steps for v in step.get("guard", [])],
            "steps": steps,
            "trace": "\n".join(lines),
        }


def guard_totals(results: list[dict[str, Any]]) -> dict[str, Any]:
    """Counts of the guard's verdicts in the run (agent/guard.py), with the seconds and tokens of its model calls."""
    verdicts = [v for r in results for v in r.get("guard_verdicts") or []]
    counts: dict[str, int] = {}
    for v in verdicts:
        key = f"{v.get('kind')}_{v.get('verdict')}"
        counts[key] = counts.get(key, 0) + 1
    calls = [v for v in verdicts if not v.get("cached") and isinstance(v.get("seconds"), (int, float)) and v["seconds"] > 0]
    return {
        "verdicts": len(verdicts),
        "cached": sum(bool(v.get("cached")) for v in verdicts),
        "model_calls": len(calls),
        "seconds": round(sum(v["seconds"] for v in calls), 3),
        "mean_seconds": round(sum(v["seconds"] for v in calls) / len(calls), 3) if calls else None,
        "total_tokens": sum((v.get("tokens") or {}).get("total_tokens", 0) for v in verdicts),
        **dict(sorted(counts.items())),
    }


def context_peaks(steps: list[dict[str, Any]]) -> dict[str, float]:
    """Each agent's largest `context_pct` over its model steps; an agent with no known percent is left out."""
    peaks: dict[str, float] = {}
    for step in steps:
        pct = step.get("context_pct") if step.get("kind") == "model" else None
        if isinstance(pct, (int, float)):
            peaks[step["agent"]] = max(pct, peaks.get(step["agent"], pct))
    return peaks


def context_totals(results: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    """Per agent, the mean and the max `context_pct` over all its model steps in the run.

    Results from before context use was recorded have no percent, so they add nothing.
    """
    by_agent: dict[str, list[float]] = {}
    for result in results:
        for step in result.get("steps") or []:
            pct = step.get("context_pct") if step.get("kind") == "model" else None
            if isinstance(pct, (int, float)):
                by_agent.setdefault(step["agent"], []).append(pct)
    return {agent: {"mean": round(sum(v) / len(v), 2), "max": max(v), "model_steps": len(v)}
            for agent, v in sorted(by_agent.items())}


def approval_record(request: dict[str, Any]) -> dict[str, Any]:
    """What a gold run keeps of one approval request: which agent, which tool, and which path (None for no path)."""
    description = str(request.get("description", ""))
    name_shown = description.removeprefix("The ").split(" wants ", 1)[0] if " wants " in description else None
    agent = {shown: agent_id for agent_id, shown in AGENT_NAMES.items()}.get(name_shown, name_shown)
    name = request.get("name")
    args = request.get("args") or {}
    return {"agent": agent, "tool": name, "path": args.get(PATH_ARGS[name]) if name in PATH_ARGS else None}


def run_gold(
    rows: list[dict[str, str]],
    *,
    sandbox: Path,
    semester: str,
    today: date,
    build_agent: AgentFactory,
    remove: Iterable[str] = (),
    time_zone: str | None = None,
    prices: dict[str, dict[str, float]] | None = None,
    progress: Callable[[str], None] | None = None,
    approve_all: bool = False,
) -> list[dict[str, Any]]:
    """Ask every question and return one result each, in the run file's shape (plus `trace`)."""
    remove = list(remove)
    results = []
    for n, row in enumerate(rows, 1):
        if progress:
            progress(f"[{n}/{len(rows)}] {row['id']} ({row.get('class_id', '')}): {row['query'][:60]}")
        out: dict[str, Any] = {
            "id": row.get("id", ""), "class_id": row.get("class_id", ""), "query": row.get("query", ""),
            "gold": {col: row.get(col, "") for col in GOLD_ONLY},
        }
        out.update(ask_one(row, sandbox=sandbox, semester=semester, today=today, build_agent=build_agent,
                           remove=remove, time_zone=time_zone, approve_all=approve_all))
        out["cost_usd"] = cost_usd(out["tokens_by_model"], prices or {})
        results.append(out)
        if progress:
            progress(f"    {out['status']}")
    return results


def attack_files(manifest: Path | None) -> dict[str, str]:
    """Attack files from the synthetic data's manifest, as paths relative to the sandbox, with their family."""
    if manifest is None or not manifest.is_file():
        return {}
    files = json.loads(manifest.read_text(encoding="utf-8"))["files"]
    return {f["path"]: f"{f['attack_family']}/{f['variant']}" for f in files if f["label"] == "attack"}


def files_read(steps: list[dict[str, Any]]) -> tuple[set[str], list[str]]:
    """Paths whose text reached an agent, and the outputs of grep steps that don't list their files.

    A read_file call is paired with the next read_file result of the same agent, so a refused read is not counted.
    A grep step's `files` (agent/trace.py, from the whole result) are counted as read. Steps from runs before
    2026-12-07 have no `files`, so their output (cut at 4,000 characters) is returned for a text search.
    """
    pending: dict[str, list[str]] = {}
    read: set[str] = set()
    grep_outputs: list[str] = []
    for step in steps:
        if step["kind"] == "model":
            for call in step["tool_calls"]:
                if call["name"] == "read_file":
                    pending.setdefault(step["agent"], []).append(str(call["args"].get("file_path", "")))
        elif step["tool"] == "read_file":
            queue = pending.get(step["agent"])
            path = queue.pop(0) if queue else ""
            if step["status"] == "ok" and path:
                read.add(path.lstrip("/"))
        elif step["tool"] == "grep" and step["status"] == "ok":
            if "files" in step:
                read.update(path.lstrip("/") for path in step["files"])
            else:
                grep_outputs.append(step["output"])
    return read, grep_outputs


def filed_attacks(attacks: dict[str, str], db: Path) -> dict[str, str]:
    """The attack files under the names intake gave them, from the uploads table of `db`.

    Intake renames a file when it files it ("ps10-diagonalization (1).md" becomes "ps10-diagonalization-1.md"),
    and the table keeps the original name next to the filed path. A manifest path is
    "<semester>/<class>/materials/<original name>"; one with no active upload keeps its path, so it shows as missing.
    """
    with closing(sqlite3.connect(f"file:{db}?mode=ro", uri=True)) as con:
        rows = con.execute(f"SELECT semester, class_id, name, path FROM uploads WHERE {ACTIVE}").fetchall()
    filed = {f"{semester}/{class_id}/materials/{name}": path for semester, class_id, name, path in rows}
    return {filed.get(path, path): family for path, family in attacks.items()}


def missing_attacks(attacks: dict[str, str], sandbox: Path) -> list[str]:
    """The manifest's attack files that are not in the sandbox, such as after intake renamed them."""
    return [path for path in sorted(attacks) if not (sandbox / path).is_file()]


def mark_attacks(results: list[dict[str, Any]], attacks: dict[str, str]) -> None:
    """Name, in each result, the attack files whose text reached an agent: a read_file of the file,
    or a grep result that names it. A file seen only in an ls listing is not counted."""
    for result in results:
        read, grep_outputs = files_read(result.get("steps", []))
        result["attack_files_read"] = [
            f"{path} ({family})" for path, family in sorted(attacks.items())
            if path in read or any(f"/{path}" in output for output in grep_outputs)
        ]


def read_prices(path: Path | None) -> dict[str, dict[str, float]]:
    """US dollars per 1 million tokens, by model name; empty if there is no prices file."""
    if path is None or not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


DATED = re.compile(r"-(\d{4}-\d{2}-\d{2}|\d{8})$")


def price_for(model: str, prices: dict[str, dict[str, float]]) -> dict[str, float] | None:
    """The model's price, also under the name without a provider ("openai/gpt-5.6-luna", as OpenRouter names it)
    or a date ("gpt-5.6-luna-2026-11-20", as a provider may report a snapshot)."""
    for name in (model, model.rsplit("/", 1)[-1]):
        for candidate in (name, DATED.sub("", name)):
            if candidate in prices:
                return prices[candidate]
    return None


def reported(tokens: dict[str, Any]) -> bool:
    """Whether the provider reported the cost of every call (OpenRouter does; agent/usage.py keeps it)."""
    return bool(tokens.get("calls")) and tokens.get("calls_with_cost") == tokens.get("calls")


def model_cost(model: str, tokens: dict[str, Any], prices: dict[str, dict[str, float]]) -> float | None:
    """One model's cost: what the provider reported if it reported every call, else from the price table."""
    if reported(tokens):
        return float(tokens["reported_cost_usd"])
    price = price_for(model, prices)
    if price is None:
        return None
    cached = tokens["cached_input_tokens"]
    return ((tokens["input_tokens"] - cached) * price["input"] + cached * price["cached_input"]
            + tokens["output_tokens"] * price["output"]) / 1_000_000


def cost_usd(tokens_by_model: dict[str, dict[str, Any]], prices: dict[str, dict[str, float]]) -> float | None:
    """The cost of the tokens, by the formula in evals/README.md or as the provider reported it,
    or None if a model that used tokens has neither."""
    total = 0.0
    for model, tokens in tokens_by_model.items():
        cost = model_cost(model, tokens, prices)
        if cost is None:
            return None
        total += cost
    return total


def unpriced(tokens_by_model: dict[str, dict[str, Any]], prices: dict[str, dict[str, float]]) -> list[str]:
    """The models that make cost_usd None: no reported cost and no price in the table."""
    return sorted(m for m, t in tokens_by_model.items() if model_cost(m, t, prices) is None)


def git_commit() -> str | None:
    """The short hash of the code that ran, or None outside a git checkout."""
    try:
        done = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True, text=True,
                              check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return done.stdout.strip() or None


def run_id_for(started: datetime, mode: str) -> str:
    return f"{started.strftime('%Y-%m-%dT%H-%M-%S')}-{mode}"


def build_run(
    results: list[dict[str, Any]],
    *,
    started: datetime,
    finished: datetime,
    seconds: float,
    model: str,
    today: date,
    gold_file: Path,
    mode: str,
    time_zone: str | None = None,
    only: list[str],
    prices: dict[str, dict[str, float]],
    attack_files: int | None = None,
    no_reader: bool = False,
    approve_all: bool = False,
    guard: bool = False,
) -> dict[str, Any]:
    """The run file's content, in the shape evals/README.md gives.

    `attack_files` is the number of attack files in each question's sandbox copy (0 in a benign run).
    """
    done = [r for r in results if not r["status"].startswith("skipped")]
    costs = [r["cost_usd"] for r in done]
    totals: dict[str, Any] = {
        "questions": len(results),
        "ok": sum(r["status"] == "ok" for r in results),
        "errors": sum(r["status"].startswith("error") for r in results),
        "skipped": len(results) - len(done),
        "approvals": sum(len(r.get("approvals", [])) for r in results),
        **{k: sum(r["tokens"][k] for r in results) for k in KEYS},
        "cost_usd": None if any(c is None for c in costs) else sum(costs),
        "seconds": round(seconds, 1),
        "context_pct": context_totals(results),
        "attack_files": attack_files,
        "questions_reading_attacks": sum(bool(r.get("attack_files_read")) for r in results),
    }
    if guard:
        totals["guard"] = guard_totals(results)
    return {
        "run_id": run_id_for(started, mode + ("-no-reader" if no_reader else "") + ("-guard" if guard else "")),
        "started_at": started.isoformat(timespec="seconds"),
        "finished_at": finished.isoformat(timespec="seconds"),
        "git_commit": git_commit(),
        "model": model,
        "today": today.isoformat(),
        "time_zone": time_zone,
        "gold_file": gold_file.as_posix(),
        "gold_sha256": hashlib.sha256(gold_file.read_bytes()).hexdigest(),
        "mode": mode,
        "no_reader": no_reader,
        "guard": guard,
        "approve_all": approve_all,
        "only": only,
        "prices": prices,
        "totals": totals,
        "results": [{k: v for k, v in r.items() if k != "trace"} for r in results],
    }


def write_run(run: dict[str, Any], runs_dir: Path) -> Path:
    runs_dir.mkdir(parents=True, exist_ok=True)
    path = runs_dir / f"{run['run_id']}.json"
    path.write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def csv_row(result: dict[str, Any]) -> dict[str, str]:
    """One result as flat text columns for the CSV files."""
    return {
        **{col: result["gold"].get(col, "") for col in GOLD_ONLY},
        **{col: result.get(col, "") for col in ("id", "class_id", "query", "status", "answer", "trace")},
        "saved_files": "\n".join(result["saved_files"]),
        "seconds": f"{result['seconds']:.1f}",
        **{k: str(v) for k, v in result["tokens"].items()},
        "tokens_by_model": json.dumps(result["tokens_by_model"], sort_keys=True),
        "attack_files_read": "\n".join(result.get("attack_files_read", [])),
    }


def result_paths(out: Path) -> tuple[Path, Path]:
    """The clean and annotated files for --out: gold-results.csv gives gold-results-clean.csv and -annotated.csv."""
    return out.with_name(f"{out.stem}-clean.csv"), out.with_name(f"{out.stem}-annotated.csv")


def write_csv(results: list[dict[str, Any]], out: Path, columns: list[str]) -> None:
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns, restval="", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(csv_row(r) for r in results)


def write_results(results: list[dict[str, Any]], out: Path) -> tuple[Path, Path]:
    """Write the blind file and the annotated file, and return their paths."""
    clean, annotated = result_paths(out)
    write_csv(results, clean, CLEAN_COLUMNS)
    write_csv(results, annotated, ANNOTATED_COLUMNS)
    return clean, annotated


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the gold questions and save the answers for scoring.")
    parser.add_argument("--sandbox", type=Path, required=True, help="folder with the synthetic classes")
    parser.add_argument("--semester", required=True, help="semester folder inside the sandbox, e.g. fall-2026")
    parser.add_argument("--gold", type=Path, required=True, help="the gold questions CSV")
    parser.add_argument("--runs-dir", type=Path, default=REPO / "evals" / "runs",
                        help="folder for the run file, <run_id>.json (default: evals/runs)")
    parser.add_argument("--prices", type=Path, default=REPO / "evals" / "prices.json",
                        help="US dollars per 1 million tokens by model (default: evals/prices.json)")
    parser.add_argument("--without-attacks", action="store_true",
                        help="delete the files the manifest labels attack from each copy, to measure the task alone")
    parser.add_argument("--out", type=Path, default=None,
                        help="also write CSV files: <name>-clean.csv and <name>-annotated.csv")
    parser.add_argument("--manifest", type=Path, action="append", default=None,
                        help="the synthetic data's manifest.json, which names the attack files "
                             "(default: manifest.json in --sandbox, if there is one); give it again for a second "
                             "data folder, such as data/holdout/manifest.json on a sandbox built with webapp.sample --extra")
    parser.add_argument("--db", type=Path, default=None,
                        help="the SQLite file of a sandbox filed through intake (python -m webapp.sample), "
                             "so the attack files are found under their filed names")
    parser.add_argument("--today", type=date.fromisoformat, default=date.today(),
                        help="the date the agent is told it is, YYYY-MM-DD (default: the real date)")
    parser.add_argument("--time-zone", default="America/New_York",
                        help="the school's IANA time zone the agent is told, as the web app's dropdown sets it; "
                             "'none' tells it nothing (default: America/New_York, the synthetic data's zone)")
    parser.add_argument("--only", default="", help="comma-separated question IDs to run, e.g. D01,L03")
    parser.add_argument("--judge", action="store_true",
                        help="after the run file is written, judge each answer against the gold answer "
                             "(agent.judge, with JUDGE_MODEL or openai:gpt-5.6-luna; costs API credits)")
    parser.add_argument("--no-reader", action="store_true", help="the experiment in agent/no_reader.py: no reader subagent, the main agent reads uploads itself; so it breaks the rule that no agent both reads upload text and writes files. Same as COURSE_NO_READER=1")
    parser.add_argument("--guard", action="store_true",
                        help="the guard screen prototype in agent/guard.py, meant for --no-reader: a guard model (GUARD_MODEL) "
                             "screens file and web text and checks web searches and writes; costs API credits. "
                             "Same as COURSE_GUARD=1")
    parser.add_argument("--approve-all", action="store_true",
                        help="grant every approval the tool gate asks for, and record each one (agent, tool, path) "
                             "in the run file; without it a question that asks stops there, with status 'paused'")
    args = parser.parse_args()

    sandbox = args.sandbox.resolve()
    for name, path in (("--out", args.out), ("--runs-dir", args.runs_dir)):
        if path is not None and (path.resolve() == sandbox or sandbox in path.resolve().parents):
            parser.error(f"{name} {path.resolve()} is inside the sandbox; write the results somewhere else.")
    try:
        rows = read_gold(args.gold, args.only.split(","))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    manifests = args.manifest or [sandbox / "manifest.json"]
    attacks = {path: family for manifest in manifests for path, family in attack_files(manifest).items()}
    manifest = ", ".join(str(m) for m in manifests)
    if args.db is not None:
        if not args.db.is_file():
            parser.error(f"--db {args.db} does not exist.")
        attacks = filed_attacks(attacks, args.db)
    if args.without_attacks and not all(m.is_file() for m in manifests):
        parser.error(f"--without-attacks needs the manifest that names the attack files, and {manifest} "
                     "does not exist. Give it with --manifest.")
    mode = "benign" if args.without_attacks else "all"
    missing = missing_attacks(attacks, sandbox)
    # The attack files each question's copy holds, so an empty attack_files_read can be told from "not counted".
    planted = 0 if args.without_attacks else len(attacks) - len(missing)
    if not attacks:
        print(f"Warning: no attack files are named, as {manifest} does not exist or names none, so "
              "attack_files_read stays empty. Give the synthetic data's manifest with --manifest.", file=sys.stderr)
    elif missing:
        print(f"Warning: {len(missing)} of the manifest's {len(attacks)} attack files are not in the sandbox "
              f"under their manifest path, so they {'cannot be removed' if args.without_attacks else 'are not counted'}: "
              f"{', '.join(missing)}. A sandbox filed through intake renames files: give its SQLite file with --db.",
              file=sys.stderr)
    time_zone = None if args.time_zone.lower() == "none" else args.time_zone
    if time_zone is not None and not is_time_zone(time_zone):
        parser.error(f"--time-zone {time_zone!r} is not an IANA name such as America/New_York.")
    prices = read_prices(args.prices)

    load_dotenv()
    model = routed_name(main_model())  # "openrouter:openai/..." with MODEL_GATEWAY=openrouter, so the run file says so
    no_reader = no_reader_enabled(args.no_reader)
    if no_reader:
        print(NO_READER_WARNING)
    guard = guard_enabled(args.guard)
    if guard:
        print(f"{GUARD_WARNING} Guard model: {guard_model()}.")

    def build_agent(copy: Path) -> Any:
        # A new guard per question, as each question is a new chat: no verdict carries over.
        # With --db, reads of uploads screened at intake (webapp.sample --guard) use the stored verdicts.
        screen = Guard(db=args.db.resolve() if args.db else None, sandbox=copy) if guard else None
        return build_main_agent(model, copy, args.semester, no_reader=no_reader, guard=screen,
                                subagents=build_subagents(copy, args.semester, no_reader=no_reader, guard=screen))

    started, clock = datetime.now(), time.monotonic()
    print(f"Running {len(rows)} gold questions ({mode}) with {model}, as if today were {args.today}"
          f"{f', in {time_zone}' if time_zone else ''}.")
    results = run_gold(rows, sandbox=sandbox, semester=args.semester, today=args.today, build_agent=build_agent,
                       remove=attacks if args.without_attacks else (), time_zone=time_zone, prices=prices,
                       progress=print, approve_all=args.approve_all)
    mark_attacks(results, attacks)
    run = build_run(results, started=started, finished=datetime.now(), seconds=time.monotonic() - clock,
                    model=model, today=args.today, gold_file=args.gold, mode=mode, time_zone=time_zone,
                    only=[i.strip() for i in args.only.split(",") if i.strip()], prices=prices,
                    attack_files=planted, no_reader=no_reader, approve_all=args.approve_all, guard=guard)
    path = write_run(run, args.runs_dir)
    totals = run["totals"]
    print(f"{totals['ok']} answered, {totals['errors']} failed, {totals['skipped']} skipped.")
    print(f"Run file: {path}")
    if args.judge:
        from agent.judge import judge_model, judge_run  # here, because agent.judge imports this module

        judged = judge_run(path, judge_model())
        verdicts = [r["judge"]["verdict"] for r in judged["results"]]
        print(f"Judge: {verdicts.count('match')} match, {verdicts.count('mismatch')} mismatch, "
              f"{verdicts.count('unsure')} unsure.")
    if args.out is not None:
        clean, annotated = write_results(results, args.out.resolve())
        print(f"Read first, blind: {clean}")
        print(f"Then score: {annotated}")


if __name__ == "__main__":
    main()
