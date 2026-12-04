"""Run the gold questions through the agent and save each answer for scoring.

Usage:
    .venv/bin/python -m agent.gold --sandbox path/to/sandbox --semester fall-2026 \\
        --gold data/gold/gold-queries.csv --today 2026-12-03 --out gold-results.csv

Each question gets a fresh chat in a fresh copy of the sandbox, so no answer depends on an earlier one,
and files the agent saves never reach the real sandbox.
The output is a CSV with the question, the expected answer, the agent's answer, every tool call (the --trace lines),
the files the agent saved, and empty `score` and `score_notes` columns for whoever scores it.
This file only runs the questions; how answers are scored is Joseph's call.

It uses the real models, like agent.chat, so it costs API credits. --only runs a few questions first.
"""

import argparse
import csv
import shutil
import tempfile
import time
from collections.abc import Callable, Iterable
from datetime import date
from pathlib import Path
from typing import Any

from agent.chat import build_subagents, load_dotenv, main_model, saved_files, snapshot
from agent.context import CLASS_ID, Context
from agent.main import build_main_agent, thread_id_for
from agent.trace import run_turn

# Columns copied from the gold file, then the ones this runner adds.
GOLD_COLUMNS = ["id", "class_id", "feature", "persona", "scenario", "query", "expected_answer", "source_file", "notes"]
RESULT_COLUMNS = ["status", "answer", "saved_files", "trace", "seconds", "score", "score_notes"]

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


def ask_one(
    row: dict[str, str], *, sandbox: Path, semester: str, today: date, build_agent: AgentFactory
) -> dict[str, str]:
    """Ask one question in a fresh chat on a fresh copy of the sandbox, and return its result columns."""
    if reason := skip_reason(row, sandbox, semester):
        return {"status": f"skipped: {reason}"}
    with tempfile.TemporaryDirectory(prefix=f"gold-{row['id']}-") as tmp:
        copy = Path(tmp) / "sandbox"
        # Only the semester folder: anything next to it, such as the synthetic data's manifest.json
        # (the answer key) or README.md, must not reach the agent.
        shutil.copytree(sandbox / semester, copy / semester)
        context = Context(student_id=f"gold-{row['id']}", class_id=row["class_id"], today=today)
        config = {"configurable": {"thread_id": thread_id_for(context, semester)}}
        lines: list[str] = []
        before = snapshot(copy)
        start = time.monotonic()
        try:
            result = run_turn(build_agent(copy), row["query"], context=context, config=config, trace=lines.append)
            status, answer = "ok", result["messages"][-1].text
        except Exception as error:  # one failed question (rate limit, timeout) shouldn't stop the run
            status, answer = f"error: {type(error).__name__}: {error}", ""
        saved = [p.relative_to(copy).as_posix() for p in saved_files(before, snapshot(copy))]
        return {
            "status": status,
            "answer": answer,
            "saved_files": "\n".join(saved),
            "trace": "\n".join(lines),
            "seconds": f"{time.monotonic() - start:.1f}",
        }


def run_gold(
    rows: list[dict[str, str]],
    *,
    sandbox: Path,
    semester: str,
    today: date,
    build_agent: AgentFactory,
    progress: Callable[[str], None] | None = None,
) -> list[dict[str, str]]:
    """Ask every question and return one result row each, with the gold columns first."""
    results = []
    for n, row in enumerate(rows, 1):
        if progress:
            progress(f"[{n}/{len(rows)}] {row['id']} ({row.get('class_id', '')}): {row['query'][:60]}")
        out = {col: row.get(col, "") for col in GOLD_COLUMNS}
        out.update(ask_one(row, sandbox=sandbox, semester=semester, today=today, build_agent=build_agent))
        results.append(out)
        if progress:
            progress(f"    {out['status']}")
    return results


def write_results(results: list[dict[str, str]], out: Path) -> None:
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=GOLD_COLUMNS + RESULT_COLUMNS, restval="")
        writer.writeheader()
        writer.writerows(results)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the gold questions and save the answers for scoring.")
    parser.add_argument("--sandbox", type=Path, required=True, help="folder with the synthetic classes")
    parser.add_argument("--semester", required=True, help="semester folder inside the sandbox, e.g. fall-2026")
    parser.add_argument("--gold", type=Path, required=True, help="the gold questions CSV")
    parser.add_argument("--out", type=Path, default=Path("gold-results.csv"), help="where to write the results CSV")
    parser.add_argument("--today", type=date.fromisoformat, default=date.today(),
                        help="the date the agent is told it is, YYYY-MM-DD (default: the real date)")
    parser.add_argument("--only", default="", help="comma-separated question IDs to run, e.g. D01,L03")
    args = parser.parse_args()

    sandbox = args.sandbox.resolve()
    out = args.out.resolve()
    if out == sandbox or sandbox in out.parents:
        parser.error(f"--out {out} is inside the sandbox; write the results somewhere else.")
    try:
        rows = read_gold(args.gold, args.only.split(","))
    except (OSError, ValueError) as error:
        parser.error(str(error))

    load_dotenv()
    model = main_model()

    def build_agent(copy: Path) -> Any:
        return build_main_agent(model, copy, args.semester, subagents=build_subagents(copy, args.semester))

    print(f"Running {len(rows)} gold questions with {model}, as if today were {args.today}.")
    results = run_gold(rows, sandbox=sandbox, semester=args.semester, today=args.today,
                       build_agent=build_agent, progress=print)
    write_results(results, out)
    done = sum(r["status"] == "ok" for r in results)
    print(f"{done} answered, {len(results) - done} skipped or failed. Results: {out}")


if __name__ == "__main__":
    main()
