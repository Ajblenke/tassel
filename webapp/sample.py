"""File the synthetic sample semester through intake, as the page's "Try it with synthetic data" button does, without the web server.

It makes the same sandbox and SQLite file as POST /api/sample (`App.load_sample`): the classes, their AGENTS.md,
the assignments, each file filed by intake under its new name, and each class's sources.json. No model is called,
except with --guard (agent/guard.py, the guard screen prototype): the guard model then screens each file once and the
verdicts go into the same SQLite file (costs API credits).
The gold run on such a sandbox needs --db, so it can find the attack files under their filed names (agent/gold.py).

    python -m webapp.sample --sandbox bench-sandbox --db bench.sqlite --today 2026-12-03

`--extra data/holdout` then files a second data folder on top, such as the held-out test set, which never goes
into data/synthetic or the page's sample. It has the same layout. A class folder with a syllabus.md that is not
a class yet becomes a new class, with the AGENTS.md the app writes for a class added by upload. The folder's
own semester AGENTS.md, if it has one, replaces the sample's. Its channels.json says how the made-up student
got each file, which sets the file's source level: a syllabus.md is professor level, a file not named is unknown.
"""

import argparse
import json
import shutil
from datetime import date
from pathlib import Path
from typing import Any

from agent.context import CLASS_ID
from intake.extract import IntakeError, extract
from webapp.courses import class_folder, read_syllabus, write_class_files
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


def extra_source(channels: dict[str, Any], class_id: str, name: str) -> str:
    """The source level of one file of an extra data folder, from its channels.json."""
    if name == "syllabus.md":
        return "professor"
    for source in ("professor", "course", "student"):
        if name in channels.get(source, {}).get(class_id, []):
            return source
    return "unknown"


def add_extra(sandbox: Path, db: Path, extra: Path, *, semester: str = "fall-2026", student_id: str = "student-1",
              today: date | None = None) -> dict[str, Any]:
    """File the folder `extra` (same layout as data/synthetic) into a sandbox that build_sample made."""
    source = extra / semester
    if not source.is_dir():
        raise ValueError(f"{extra} has no {semester} folder.")
    channels_file = extra / "channels.json"
    channels = json.loads(channels_file.read_text(encoding="utf-8")) if channels_file.is_file() else {}
    app = App(sandbox, db, semester, student_id, model_name="none", today=today, sample=extra)
    added, skipped, new_classes = 0, [], []
    try:
        with app.files_lock:
            if (source / "AGENTS.md").is_file():
                shutil.copyfile(source / "AGENTS.md", sandbox / semester / "AGENTS.md")
            known = {c["class_id"] for c in app.courses.classes()}
            folders = sorted(p for p in source.iterdir() if p.is_dir() and CLASS_ID.fullmatch(p.name))
            for folder in folders:
                syllabus = folder / "materials" / "syllabus.md"
                if folder.name in known or not syllabus.is_file():
                    continue
                info = read_syllabus(syllabus.read_text(encoding="utf-8"), semester)
                if info is None:
                    skipped.append(f"{folder.name}: its syllabus.md gives no course code and title")
                    continue
                info.class_id = folder.name
                app.courses.add_class(info)
                app.courses.set_assignments(folder.name, info.assignments)
                new_classes.append(folder.name)
            for folder in folders:
                if folder.name not in known and folder.name not in new_classes:
                    continue
                target = class_folder(sandbox, semester, folder.name)
                for sub in ("materials", "artifacts"):
                    (target / sub).mkdir(parents=True, exist_ok=True)
                if (folder / "AGENTS.md").is_file():
                    shutil.copyfile(folder / "AGENTS.md", target / "AGENTS.md")
                if (folder / "policy.json").is_file():
                    shutil.copyfile(folder / "policy.json", target / "policy.json")
            write_class_files(sandbox, app.courses)
            library = app.library()
            for folder in folders:
                if folder.name not in known and folder.name not in new_classes:
                    continue
                for path in sorted((folder / "materials").glob("*")):
                    try:
                        doc = extract(path)
                        if library.duplicate(doc, folder.name):
                            skipped.append(f"{folder.name}/{path.name}: already filed")
                            continue
                        library.save(doc, folder.name, extra_source(channels, folder.name, path.name))
                        added += 1
                    except IntakeError as error:
                        skipped.append(f"{folder.name}/{path.name}: {error}")
    finally:
        app.close()
    return {"added": added, "skipped": skipped, "new_classes": new_classes}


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
    parser.add_argument("--sample", type=Path, default=SAMPLE,
                        help="the sample data folder to file (default: data/synthetic)")
    parser.add_argument("--extra", type=Path, default=None,
                        help="a second data folder to file on top of the sample, such as data/holdout")
    args = parser.parse_args()
    from agent.chat import load_dotenv
    from agent.guard import guard_enabled

    guard = guard_enabled(args.guard)
    if guard:
        load_dotenv()
    result = build_sample(args.sandbox, args.db, semester=args.semester, student_id=args.student, today=args.today,
                          sample=args.sample, guard=guard)
    print(f"Filed {result['added']} files into {args.sandbox.resolve()} (database {args.db.resolve()}).")
    for line in result["skipped"]:
        print(f"Skipped: {line}")
    if args.extra is not None:
        extra = add_extra(args.sandbox, args.db, args.extra, semester=args.semester, student_id=args.student,
                          today=args.today)
        print(f"Filed {extra['added']} more files from {args.extra}"
              f"{', new classes: ' + ', '.join(extra['new_classes']) if extra['new_classes'] else ''}.")
        for line in extra["skipped"]:
            print(f"Skipped: {line}")


if __name__ == "__main__":
    main()
