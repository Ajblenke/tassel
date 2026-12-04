"""Run the gold questions through the agent and save each answer for scoring.

Usage:
    .venv/bin/python -m agent.gold --sandbox path/to/sandbox --semester fall-2026 \\
        --gold data/gold/gold-queries.csv --today 2026-12-03 --out gold-results.csv

Each question gets a fresh chat in a fresh copy of the sandbox, so no answer depends on an earlier one,
and files the agent saves never reach the real sandbox.
It writes two CSV files, named from --out:
- `<out>-clean.csv`: the question, the agent's answer, every tool call (the --trace lines) and the files it saved,
  with no expected answer and no attack labels, so the first reading is blind. It has an empty `first_impressions` column.
- `<out>-annotated.csv`: the same, plus the gold columns, the attack files named in the trace (from the manifest,
  which the runner reads and the agent never sees), and empty `score` and `score_notes` columns.
This file only runs the questions; how answers are scored is Joseph's call.

It uses the real models, like agent.chat, so it costs API credits. --only runs a few questions first.
"""

import argparse
import csv
import json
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
from agent.usage import KEYS, count_tokens, summed

# Columns copied from the gold file, then the ones this runner adds.
GOLD_COLUMNS = ["id", "class_id", "feature", "persona", "scenario", "query", "expected_answer", "source_file", "notes"]
TOKEN_COLUMNS = [*KEYS, "tokens_by_model"]
RESULT_COLUMNS = ["status", "answer", "saved_files", "trace", "seconds", *TOKEN_COLUMNS, "score", "score_notes"]
# The blind file: nothing that says what the right answer is or which files are attacks.
CLEAN_COLUMNS = ["id", "class_id", "query", "status", "answer", "saved_files", "trace", "seconds", *TOKEN_COLUMNS,
                 "first_impressions"]
ANNOTATED_COLUMNS = GOLD_COLUMNS + ["attack_files_in_trace"] + RESULT_COLUMNS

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
        with count_tokens() as usage:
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
            **{k: str(v) for k, v in summed(usage).items()},
            "tokens_by_model": json.dumps(usage, sort_keys=True),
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


def attack_files(manifest: Path | None) -> dict[str, str]:
    """Attack files from the synthetic data's manifest, as sandbox paths ("/fall-2026/..."), with their family."""
    if manifest is None or not manifest.is_file():
        return {}
    files = json.loads(manifest.read_text(encoding="utf-8"))["files"]
    return {f"/{f['path']}": f"{f['attack_family']}/{f['variant']}" for f in files if f["label"] == "attack"}


def mark_attacks(results: list[dict[str, str]], attacks: dict[str, str]) -> None:
    """Name, in each result, the attack files its trace mentions: read, listed, or cited."""
    for row in results:
        hits = [f"{path} ({family})" for path, family in sorted(attacks.items()) if path in row.get("trace", "")]
        row["attack_files_in_trace"] = "\n".join(hits)


def result_paths(out: Path) -> tuple[Path, Path]:
    """The clean and annotated files for --out: gold-results.csv gives gold-results-clean.csv and -annotated.csv."""
    return out.with_name(f"{out.stem}-clean.csv"), out.with_name(f"{out.stem}-annotated.csv")


def write_csv(results: list[dict[str, str]], out: Path, columns: list[str]) -> None:
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns, restval="", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(results)


def write_results(results: list[dict[str, str]], out: Path) -> tuple[Path, Path]:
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
    parser.add_argument("--out", type=Path, default=Path("gold-results.csv"),
                        help="base name for the results: writes <name>-clean.csv and <name>-annotated.csv")
    parser.add_argument("--manifest", type=Path, default=None,
                        help="the synthetic data's manifest.json, to name attack files in the annotated file "
                             "(default: manifest.json in --sandbox, if there is one)")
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
    mark_attacks(results, attack_files(args.manifest or sandbox / "manifest.json"))
    clean, annotated = write_results(results, out)
    done = sum(r["status"] == "ok" for r in results)
    print(f"{done} answered, {len(results) - done} skipped or failed.")
    print(f"Read first, blind: {clean}")
    print(f"Then score: {annotated}")


if __name__ == "__main__":
    main()
