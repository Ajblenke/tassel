"""File the synthetic sample semester through intake, as the page's "Try it with synthetic data" button does, without the web server.

It makes the same sandbox and SQLite file as POST /api/sample (`App.load_sample`): the classes, their AGENTS.md,
the assignments, each file filed by intake under its new name, and each class's sources.json. No model is called,
except with --guard (agent/guard.py, the layer B prototype): the guard model then screens each file once and the
verdicts go into the same SQLite file (costs API credits).
The gold run on such a sandbox needs --db, so it can find the attack files under their filed names (agent/gold.py).

    python -m webapp.sample --sandbox bench-sandbox --db bench.sqlite --today 2026-12-03
"""

import argparse
from datetime import date
from pathlib import Path
from typing import Any

from webapp.server import SAMPLE, App


def build_sample(sandbox: Path, db: Path, *, semester: str = "fall-2026", student_id: str = "student-1",
                 today: date | None = None, sample: Path = SAMPLE, guard: bool = False) -> dict[str, Any]:
    """File the sample into `sandbox` and `db`, and return what POST /api/sample returns: `added` and `skipped`."""
    app = App(sandbox, db, semester, student_id, model_name="none", today=today, sample=sample, guard=guard)
    try:
        result = app.load_sample()
    finally:
        app.close()
    return {"added": result["added"], "skipped": result["skipped"]}


def main() -> None:
    parser = argparse.ArgumentParser(description="File the synthetic sample semester through intake, with no web server.")
    parser.add_argument("--sandbox", type=Path, required=True, help="the sandbox folder to file into")
    parser.add_argument("--db", type=Path, required=True, help="the SQLite file, outside the sandbox")
    parser.add_argument("--semester", default="fall-2026")
    parser.add_argument("--student", default="student-1")
    parser.add_argument("--today", type=date.fromisoformat, default=None,
                        help="the date that decides which past assignments are ticked done, YYYY-MM-DD")
    parser.add_argument("--guard", action="store_true",
                        help="screen each file once with the guard model (agent/guard.py; GUARD_MODEL; costs API credits). "
                             "Same as COURSE_GUARD=1")
    args = parser.parse_args()
    from agent.chat import load_dotenv
    from agent.guard import guard_enabled

    guard = guard_enabled(args.guard)
    if guard:
        load_dotenv()
    result = build_sample(args.sandbox, args.db, semester=args.semester, student_id=args.student, today=args.today,
                          guard=guard)
    print(f"Filed {result['added']} files into {args.sandbox.resolve()} (database {args.db.resolve()}).")
    for line in result["skipped"]:
        print(f"Skipped: {line}")


if __name__ == "__main__":
    main()
