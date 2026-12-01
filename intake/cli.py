"""The `course` command: add, check, and list uploads. It makes no model call."""

import argparse
import logging
import sys
import unicodedata
from pathlib import Path

from intake.extract import Document, IntakeError, extract
from intake.lint import Finding, lint
from intake.match import guess_class
from intake.store import SOURCES, Library


def safe(text: str) -> str:
    """Upload text must not send control codes to the terminal."""
    return "".join(c if not unicodedata.category(c).startswith("C") else "?" for c in text)


def clean_path(text: str) -> Path:
    """A path as a terminal pastes it after a drag: maybe quoted, maybe with escaped spaces."""
    text = text.strip()
    if len(text) > 1 and text[0] == text[-1] and text[0] in "'\"":
        text = text[1:-1]
    path = Path(text).expanduser()
    return path if path.exists() else Path(text.replace("\\ ", " ")).expanduser()


def show(findings: list[Finding]) -> None:
    grouped: dict[tuple[str, str], list[int]] = {}
    for f in findings:
        pages = grouped.setdefault((f.level, f.message), [])
        if f.page and f.page not in pages:
            pages.append(f.page)
    for (level, message), pages in grouped.items():
        where = f" (page {', '.join(map(str, pages))})" if pages else ""
        print(f"  {level.upper()}: {safe(message)}{where}")


def choose(question: str, options: list[str], default: int | None = None) -> int:
    print(question)
    for i, option in enumerate(options, 1):
        print(f"  {i}. {safe(option)}")
    while True:
        answer = input(f"> [{default + 1}] " if default is not None else "> ").strip()
        if not answer and default is not None:
            return default
        if answer.isdecimal() and 1 <= int(answer) <= len(options):
            return int(answer) - 1
        print("Type one of the numbers.")


def add(args: argparse.Namespace, library: Library, doc: Document, findings: list[Finding]) -> int:
    show(findings)
    if any(f.level == "stop" for f in findings):
        print("Not added.")
        return 1
    if any(f.level == "ask" for f in findings) and not args.accept:
        if choose("The checks found problems. Add it anyway?", ["No", "Yes"], 0) == 0:
            print("Not added.")
            return 1
    class_id = args.class_id
    if not class_id:
        classes = library.classes()
        if not classes:
            raise IntakeError("There are no class folders yet.")
        guess = guess_class(doc.name, doc.text, classes)
        class_id = classes[choose("Which class?", classes, classes.index(guess) if guess else None)]
    if name := library.duplicate(doc, class_id):
        print(f"Already added as {safe(name)}.")
        return 0
    replaces = args.replaces
    matches = library.matches(doc, class_id)
    if matches and replaces is None and not args.new:
        options = ["No, it is a new document"] + [f"Yes, it replaces {m.name} ({m.score:.0%} the same)" for m in matches]
        picked = choose("This looks like a file you already added. Is it a new version?", options)
        replaces = matches[picked - 1].id if picked else None
    source = args.source or list(SOURCES)[
        choose("Where is it from?", ["The professor's own channel", "Course material", "Your own notes", "Not sure"], 3)
    ]
    target = library.save(doc, class_id, source, replaces=replaces)
    print(f"Added {safe(doc.name)} to {class_id}: {len(doc.pages)} page(s), {target.relative_to(library.sandbox).as_posix()}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="course", description="File course documents.")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="run the checks and save nothing")
    check.add_argument("file")
    adder = commands.add_parser("add", help="check a file and add it to a class")
    adder.add_argument("file", nargs="?", help="leave out to be asked; you can drag the file in")
    lister = commands.add_parser("list", help="list the added files")
    for p in (adder, lister):
        p.add_argument("--sandbox", type=Path, required=True)
        p.add_argument("--semester", required=True)
        p.add_argument("--db", type=Path, default=Path("course-assistant.sqlite"))
        p.add_argument("--student", default="student-1")
        p.add_argument("--class", dest="class_id")
    adder.add_argument("--source", choices=list(SOURCES))
    adder.add_argument("--accept", action="store_true", help="accept ASK findings")
    version = adder.add_mutually_exclusive_group()
    version.add_argument("--replaces", type=int, metavar="ID", help="this is a new version of upload ID")
    version.add_argument("--new", action="store_true", help="this is a new document")
    args = parser.parse_args(argv)
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)  # its repair notes mean nothing to a student
    try:
        if args.command == "list":
            for row in Library(args.sandbox, args.db, args.student, args.semester).active(args.class_id):
                print(f"{row['id']}  {row['class_id']}  {safe(row['name'])}  source: {row['source']} (level {row['level']})")
            return 0
        name = args.file or input("Drag a file here, or type its path: ")
        library = Library(args.sandbox, args.db, args.student, args.semester) if args.command == "add" else None
        doc = extract(clean_path(name))
        findings = lint(doc)
        if library is None:
            show(findings)
            print(f"{len(doc.pages)} page(s), {len(findings)} finding(s).")
            return 1 if any(f.level == "stop" for f in findings) else 0
        return add(args, library, doc, findings)
    except (IntakeError, ValueError) as error:
        print(f"Error: {safe(str(error))}", file=sys.stderr)
        return 2
    except (EOFError, KeyboardInterrupt):
        print("\nNot added.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
