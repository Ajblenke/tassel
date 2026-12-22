"""Chat with the main agent in the terminal, one class at a time.

Usage:
    .venv/bin/python -m agent.chat --sandbox path/to/sandbox --semester fall-2026 [--class designing-ai-agents]

Without --class, the app lists the semester's classes and asks which one.
In the chat, `/class <id>` switches to that class's chat, and `/class` alone lists the classes to choose from.

Chats are saved in a SQLite file (--db, D43), so running it again for the same class goes on where it stopped.
--trace prints every tool call and gate refusal to stderr as it happens, each with its seconds and, for a model call, how full its context window was, such as [1.23 s, ctx 14%] (no extra tokens); save it with 2> trace.txt.

Every turn's tokens are saved in the same SQLite file (table token_usage, agent/usage.py); --token-limit sets
your own daily limit.

Needs OPENAI_API_KEY, from the environment or a local .env file; with MODEL_GATEWAY=openrouter, an OpenRouter key
instead (OPENROUTER_API_KEY, or GUARD_API_KEY), see agent/models.py.
AGENT_MODEL, ARTIST_MODEL, READER_MODEL and RESEARCHER_MODEL set each agent's model (D25):
agents that make decisions about the material get a strong model, agents that only collect it a small one.
"""

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path
from typing import Any, Callable

from agent.approvals import record_approval, request_path
from agent.context import CLASS_ID, Context
from agent.artist import build_artist
from agent.guard import GUARD_WARNING, Guard, guard_enabled, guard_model
from agent.main import build_main_agent, thread_id_for
from agent.models import make_model
from agent.no_reader import NO_READER_WARNING, app_uses_no_reader
from agent.progress import make_progress_tools, marked_in_turn
from agent.reader import build_reader
from agent.researcher import build_researcher
from agent.search import duckduckgo_search
from agent.storage import check_db_path, open_checkpointer
from agent.trace import run_turn
from agent.usage import count_tokens, limit_message, record_usage, tokens_on


def load_dotenv(path: Path = Path(".env")) -> None:
    """Read KEY=VALUE lines from .env into the environment, without overriding what is already set."""
    if not path.is_file():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]  # KEY="value" is the usual .env form; the quotes are not part of the value
            os.environ.setdefault(key.strip(), value)


def main_model() -> str:
    """The main agent's model, from AGENT_MODEL. Call `load_dotenv` first."""
    return os.environ.get("AGENT_MODEL", "openai:gpt-5.6-luna")


def build_subagents(sandbox: Path, semester: str, *, no_reader: bool = False, guard: Any = None) -> list:
    """The reader, researcher and artist, each with its model from the environment.

    D25: the main agent and the artist decide, so a strong model; the reader and researcher collect, so a small one.
    For now every agent defaults to gpt-5.6-luna; the *_MODEL variables change any one.
    With `no_reader` (the experiment in agent/no_reader.py), each one uses that mode's policy table.
    With `guard` (agent/guard.py, the guard screen prototype), each one's tool gate asks the guard, and its tool results are screened.
    """
    policy = None
    if no_reader:
        from agent.no_reader import NO_READER_POLICY as policy
    specs = [
        build_reader(sandbox, semester, model=make_model(os.environ.get("READER_MODEL", "openai:gpt-5.6-luna")), no_reader=no_reader,
                     search=duckduckgo_search if no_reader else None),
        build_researcher(semester, duckduckgo_search, model=make_model(os.environ.get("RESEARCHER_MODEL", "openai:gpt-5.6-luna")),
                         policy=policy),
        build_artist(sandbox, semester, model=make_model(os.environ.get("ARTIST_MODEL", "openai:gpt-5.6-luna")), policy=policy),
    ]
    if guard is not None:
        from agent.guard import with_guard

        specs = [with_guard(spec, guard) for spec in specs]
    return specs


def ask_student(request: dict) -> dict:
    """Show one approval request from the tool gate and ask the student yes, no, or all.

    "all" approves this change and every later one in this chat session ("Approval batches" rule);
    the answer has "all": True so the caller can remember it.
    """
    print(request.get("description", "An agent wants to change a file."))
    print(json.dumps(request.get("args", {}), indent=2)[:2000])
    reply = input("Approve? [y/N/a = yes to all for the rest of this chat] ").strip().lower()
    if reply in ("a", "all"):
        return {"type": "approve", "all": True}
    if reply in ("y", "yes"):
        return {"type": "approve"}
    return {"type": "reject", "message": input("Why not? (optional) ").strip()}


def session_approver(db: Path, student_id: str, semester: str, class_id: Callable[[], str],
                     ask: Callable[[dict], dict] = ask_student) -> Callable[[dict], dict]:
    """Answers approval requests for one terminal chat session, and saves every answer (agent/approvals.py).

    After the student answers "all" in a class, later requests in that class are approved without asking,
    until the chat ends.
    """
    accept_all: set[str] = set()

    def approve(request: dict) -> dict:
        current = class_id()
        if current in accept_all:
            print(f"Accepted (yes to all is on): {request.get('name', '')} {request_path(request)}".rstrip())
            answer, how = {"type": "approve"}, "accept_all"
        else:
            answer, how = ask(request), "student"
            if answer.pop("all", False) and answer.get("type") == "approve":
                accept_all.add(current)
        record_approval(db, request, answer, how=how, student_id=student_id, semester=semester, class_id=current)
        return answer
    return approve


def snapshot(sandbox: Path) -> dict[Path, int]:
    """Every file in the sandbox and when it last changed."""
    return {p: p.stat().st_mtime_ns for p in sandbox.rglob("*") if p.is_file()}


# Files the app itself rebuilds during a turn, such as progress.json after mark_done. They are not something
# the agent made for the student, so the chat doesn't list them as saved.
APP_FILES = frozenset({"progress.json", "sources.json"})


def saved_files(before: dict[Path, int], after: dict[Path, int]) -> list[Path]:
    """Files that are new or changed between two snapshots, without the app's own files (`APP_FILES`).

    The agent sees paths inside the sandbox, such as /fall-2026/<class>/artifacts/quiz.html, and a model
    may print them as links that open nothing. These are the real paths on disk, found without the model.
    """
    return sorted(p for p, changed in after.items() if before.get(p) != changed and p.name not in APP_FILES)


def list_classes(sandbox: Path, semester: str) -> list[str]:
    """The semester's classes: folders that have an AGENTS.md, in name order."""
    folder = sandbox / semester
    if not folder.is_dir():
        return []
    return sorted(p.name for p in folder.iterdir() if (p / "AGENTS.md").is_file() and CLASS_ID.fullmatch(p.name))


def class_command(text: str) -> str | None:
    """For a `/class` line, the class asked for ("" to choose from the list); None for an ordinary message."""
    parts = text.split()
    if not parts or parts[0] != "/class":
        return None
    return parts[1] if len(parts) > 1 else ""


def resolve_class(answer: str, classes: list[str]) -> str | None:
    """A class from a typed ID or its number in the list, or None if it matches none."""
    answer = answer.strip()
    if answer.isdigit() and 1 <= int(answer) <= len(classes):
        return classes[int(answer) - 1]
    return answer if answer in classes else None


def choose_class(classes: list[str], ask=input) -> str | None:
    """Show the classes as a numbered list and ask which one; None if the student types nothing."""
    for n, class_id in enumerate(classes, 1):
        print(f"  {n}. {class_id}")
    while (answer := ask("Which class? ").strip()):
        if chosen := resolve_class(answer, classes):
            return chosen
        print(f"No class {answer!r}. Type a number from the list or a class ID.")
    return None


def positive_int(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description="Chat with the course assistant about one class.")
    parser.add_argument("--sandbox", type=Path, required=True, help="folder the agent works in")
    parser.add_argument("--semester", required=True, help="semester folder inside the sandbox, e.g. fall-2026")
    parser.add_argument("--class", dest="class_id", help="class folder, e.g. designing-ai-agents; leave out to choose")
    parser.add_argument("--student", default="student-1")
    # Placeholder location until the folder-initialization spec (piece 11) sets one. Must be outside the sandbox.
    parser.add_argument("--db", type=Path, default=Path("course-assistant.sqlite"), help="SQLite file for saved chats")
    parser.add_argument("--trace", action="store_true", help="print every tool call and gate refusal, with its seconds and context use, to stderr")
    parser.add_argument("--token-limit", type=positive_int, default=None,
                        help="your own daily token limit, for your own API key: a warning at 80%%, no new turn at"
                             " 100%%; it is checked before each turn, so one long turn can go past it")
    parser.add_argument("--reader", action="store_true", help="the reader design: only the reader subagent opens uploads, and writes need no approval. Same as COURSE_NO_READER=0. Without it, no-reader mode (agent/no_reader.py) is on: the main agent reads uploads itself and asks before each file change")
    parser.add_argument("--no-reader", action="store_true", help="no-reader mode, the default; kept so older commands still run")
    parser.add_argument("--guard", action="store_true", help="the guard screen prototype in agent/guard.py, meant for no-reader mode: a guard model (GUARD_MODEL) screens file and web text and checks web searches and writes. Same as COURSE_GUARD=1")
    args = parser.parse_args()

    sandbox = args.sandbox.resolve()
    classes = list_classes(sandbox, args.semester)
    if not classes:
        parser.error(f"No classes in {sandbox / args.semester}: each class folder needs an AGENTS.md.")
    class_id = args.class_id or choose_class(classes)
    if class_id is None:
        return
    if class_id not in classes:
        parser.error(f"No class {class_id!r} in {args.semester}. Classes: {', '.join(classes)}")
    try:
        context = Context(student_id=args.student, class_id=class_id)
        check_db_path(args.db, sandbox)
    except ValueError as error:
        parser.error(str(error))

    load_dotenv()
    model = main_model()
    no_reader = app_uses_no_reader(args.reader)
    if no_reader:
        print(NO_READER_WARNING, file=sys.stderr)
    guard = Guard(db=args.db.resolve(), sandbox=sandbox) if guard_enabled(args.guard) else None
    if guard:
        print(f"{GUARD_WARNING} Guard model: {guard_model()}.", file=sys.stderr)
    subagents = build_subagents(sandbox, args.semester, no_reader=no_reader, guard=guard)

    def open_class(class_id: str) -> tuple[Context, dict]:
        """The context and saved chat for one class; each class keeps its own history."""
        context = Context(student_id=args.student, class_id=class_id)
        config = {"configurable": {"thread_id": thread_id_for(context, args.semester)}}
        earlier = len(agent.get_state(config).values.get("messages", []))
        print(f"Chatting about {class_id} with {model}; {earlier} earlier messages in {args.db}. "
              "/class to switch, empty line to quit.")
        return context, config

    trace = (lambda line: print(line, file=sys.stderr, flush=True)) if args.trace else None
    with open_checkpointer(args.db, sandbox) as checkpointer:
        agent = build_main_agent(model, sandbox, args.semester, subagents=subagents, no_reader=no_reader, guard=guard,
                                 tools=make_progress_tools(sandbox, args.db, args.semester), checkpointer=checkpointer)
        context, config = open_class(context.class_id)
        approve = session_approver(args.db, args.student, args.semester, lambda: context.class_id)
        while (text := input("> ").strip()):
            asked = class_command(text)
            if asked is not None:
                chosen = resolve_class(asked, classes) if asked else choose_class(classes)
                if chosen:
                    context, config = open_class(chosen)
                elif asked:
                    print(f"No class {asked!r}. Classes: {', '.join(classes)}")
                continue
            allowed, note = limit_message(tokens_on(args.db, args.student, date.today()), args.token_limit)
            if note:
                print(note)
            if not allowed:
                continue
            before = snapshot(sandbox)
            try:
                with count_tokens() as usage:
                    result = run_turn(agent, text, context=context, config=config, trace=trace, approve=approve)
            finally:  # a failed or stopped turn still spent tokens, so it counts toward the limit
                record_usage(args.db, usage, student_id=args.student, semester=args.semester,
                             class_id=context.class_id)
                if trace:
                    trace(f"[tokens] {json.dumps(usage)}")
            print(result["messages"][-1].text)
            for line in marked_in_turn(result["messages"]):
                print(line)
            for path in saved_files(before, snapshot(sandbox)):
                print(f"Saved: {path}")


if __name__ == "__main__":
    main()
