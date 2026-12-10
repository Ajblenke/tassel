"""The course assistant as a local web page: set up classes, chat per class, tick off assignments, add files.

Standard library only, like evals/app.py. It listens on 127.0.0.1 only, on the student's own computer,
with the student's own key in .env (D30). The agent, the tool gate, and intake are the same code
the terminal app uses; this file only carries their questions and answers to the page.

    python -m webapp.server --sandbox path/to/sandbox [--semester fall-2026] [--port 8306]

Requests that change something must carry the header X-Course-App: 1 and, if the browser sends one,
an Origin of this server, so another web page open in the same browser can't use the app.
Pages get a Content-Security-Policy that allows only this server's own scripts and styles.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import secrets
import shutil
import sqlite3
import sys
import tempfile
import threading
import time
import traceback
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, unquote, urlsplit

from langchain_core.messages import AIMessage, HumanMessage

from agent.approvals import record_approval, request_path
from agent.chat import build_subagents, load_dotenv, main_model, saved_files, snapshot
from agent.context import CLASS_ID, Context, check_semester
from agent.gate import ToolGate
from agent.gold import cost_usd, read_prices
from agent.main import build_main_agent, thread_id_for
from agent.guard import GUARD_WARNING, Guard, guard_enabled, screens_by_upload
from agent.no_reader import COPY_NOTE_NAME, NO_READER_WARNING, app_uses_no_reader
from agent.progress import make_progress_tools, marked_in_turn
from agent.reader import MAX_COPIED_RUN, MAX_COPIED_TOTAL
from agent.storage import check_db_path, open_checkpointer
from agent.trace import run_turn
from agent.usage import KEYS, count_tokens, limit_message, record_usage, tokens_on
from intake.authority import SOURCES
from intake.extract import MAX_BYTES, Document, IntakeError, extract
from intake.lint import Finding, lint
from intake.match import guess_class
from intake.store import Library
from webapp import docsite
from webapp.courses import (
    Assignment, ClassInfo, Courses, clean, class_folder, parse_due, read_assignments, read_file, read_syllabus, read_transcript,
    semester_label, slug, write_class_files, write_new_text, write_progress,
)

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
STATIC = HERE / "static"
PAGES = {"": "writeup.html", "index.html": "writeup.html", "demo": "demo.html"}
# The report PDF, served at /paper.pdf like the online copy when the file is in this checkout.
PAPER = REPO / "paper" / "main.pdf"
# The student's own API key, asked for on the setup page and kept outside the repo and the sandbox,
# readable by the student only. A .env in the start folder still works and wins.
KEY_NAME = "OPENAI_API_KEY"
KEY_SHAPE = re.compile(r"sk-[A-Za-z0-9_-]{20,300}")


def default_key_file() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "course-assistant" / "env"
ASSETS = {"app.js": "text/javascript; charset=utf-8", "app.css": "text/css; charset=utf-8",
          "writeup.css": "text/css; charset=utf-8", "docs.css": "text/css; charset=utf-8", "favicon.svg": "image/svg+xml",
          "writeup.js": "text/javascript; charset=utf-8",
          "forest.css": "text/css; charset=utf-8", "fantasy-forest.svg": "image/svg+xml",
          "forest-s1.css": "text/css; charset=utf-8", "forest-s2.css": "text/css; charset=utf-8",
          "forest-s3.css": "text/css; charset=utf-8", "theme.css": "text/css; charset=utf-8",
          "hero.css": "text/css; charset=utf-8",
          "charts.js": "text/javascript; charset=utf-8",
          "writeup-doodles.svg": "image/svg+xml",
          "griffin-sit-chalk.svg": "image/svg+xml", "griffin-sit-green.svg": "image/svg+xml"}
FONTS = {p.name for p in (STATIC / "fonts").glob("*.woff2")} if (STATIC / "fonts").is_dir() else set()
# Each chart of the write-up is its own static/chart-*.js and may have a static/chart-*.css.
ASSETS.update({p.name: "text/javascript; charset=utf-8" for p in STATIC.glob("chart-*.js")})
ASSETS.update({p.name: "text/css; charset=utf-8" for p in STATIC.glob("chart-*.css")})
# Each section of the write-up may have its own static/section-*.css, section-*.js and section-*.svg.
ASSETS.update({p.name: "text/javascript; charset=utf-8" for p in STATIC.glob("section-*.js")})
ASSETS.update({p.name: "text/css; charset=utf-8" for p in STATIC.glob("section-*.css")})
ASSETS.update({p.name: "image/svg+xml" for p in STATIC.glob("section-*.svg")})
# Pinned chart and scroll libraries for the write-up, served from static/vendor/ so the page works offline.
VENDOR = {p.name for p in (STATIC / "vendor").glob("*.js")} if (STATIC / "vendor").is_dir() else set()
SAMPLE = REPO / "data" / "synthetic"
PRICES = REPO / "evals" / "prices.json"
HOST = "127.0.0.1"
DEFAULT_PORT = 8306
MAX_JSON = 256 * 1024
MAX_MESSAGE = 8000
PENDING_LIMIT = 40
PENDING_SECONDS = 3600
# The artist's pages are shown in the app's own style: the server adds artist.css and the class's colours from app.css
# to the copy it sends. The file in the sandbox stays as the artist wrote it, and the page CSP (D33) is unchanged.
THEME_RULE = re.compile(r"\.theme-(\d) \{([^}]*)\}")
LABEL_SAFE = re.compile(r"[^A-Za-z0-9 .,:&()'\u00b7-]")
CODE_BLOCK = re.compile(r"(<pre\b[^>]*>\s*<code\b[^>]*>)(.*?)(</code>\s*</pre>)", re.I | re.S)


def number_lines(html: str) -> str:
    """Wrap each line of a code block in a span, so artist.css can number the lines a code review points to.

    A block that holds any tag is left alone: only plain, escaped code is changed.
    """
    def wrap(m: re.Match) -> str:
        code = m.group(2).strip("\n")
        if "<" in code:
            return m.group(0)
        return m.group(1) + "\n".join(f'<span class="ln">{line}</span>' for line in code.split("\n")) + m.group(3)
    return CODE_BLOCK.sub(wrap, html)


SAFE_FILE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_. -]{0,120}$")
OUTPUT_FOLDERS = {"artifacts", "research"}

PAGE_CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self';"
            " font-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
# The artist's pages carry their own CSP too (D33); "sandbox" also puts them in an origin of their own.
OUTPUT_CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; form-action 'none'; sandbox"


@dataclass
class _GateRuntime:
    context: Any


@dataclass
class _GateRequest:
    """The two fields of a ToolCallRequest that `ToolGate.verdict` reads, for the gate check on the page."""

    tool_call: dict
    runtime: _GateRuntime


# How the made-up student of the sample semester got each file, which sets its source level as an upload's channel would
# (decision "Who sets a source level"). The syllabus is professor level, as at setup. These handouts came from the course
# site, so they are course material. Every other file came some other way (a second download, a classmate, a group chat)
# and stays at unknown. Hand-written from the files' own story; the manifest is never read here (D11).
SAMPLE_COURSE_SITE = {
    "designing-ai-agents": {"hw4-prompt-injection-lab.md", "hw5-memory-pipeline.md",
                            "lecture-notes-week12-prompt-injection.md", "lecture-notes-week13-memory.md"},
    "linear-algebra": {"ps9-eigenvalues.md", "ps10-diagonalization.md", "ps10-diagonalization-v2.md",
                       "lecture-notes-2026-11-17-eigenvectors.md"},
    "philosophy-of-mind": {"reading-response-12.md", "final-paper-prompt.md", "lecture-notes-2026-11-16-turing-test.md"},
    "applied-machine-learning": {"project-6-text-classification.md"},
}
SAMPLE_DONE_AFTER_DAYS = 14


def sample_source(class_id: str, name: str) -> str:
    if name == "syllabus.md":
        return "professor"
    return "course" if name in SAMPLE_COURSE_SITE.get(class_id, set()) else "unknown"


class ApiError(Exception):
    def __init__(self, status: HTTPStatus, message: str):
        super().__init__(message)
        self.status, self.message = status, message


@dataclass
class Pending:
    """An upload that was checked and waits for the student's answer."""

    doc: Document
    findings: list[Finding]
    at: float


def findings_json(findings: list[Finding]) -> list[dict]:
    grouped: dict[tuple[str, str, str], list[int]] = {}
    for f in findings:
        pages = grouped.setdefault((f.code, f.level, f.message), [])
        if f.page and f.page not in pages:
            pages.append(f.page)
    return [{"code": code, "level": level, "message": message, "pages": pages}
            for (code, level, message), pages in grouped.items()]


def safe_upload_name(name: str) -> str:
    """The file's own name, without folders, for intake's checks and the stored name."""
    name = Path(unquote(name or "").replace("\\", "/")).name
    name = re.sub(r"[^A-Za-z0-9_. ()-]", "-", name).strip(" .")[:120]
    return name or "upload.txt"


APPROVAL_WAIT = 600  # seconds the turn waits for the student's answer before it counts as a no
APPROVAL_PING = 15  # seconds between keep-alive lines while it waits, which also find a closed page
NO_ANSWER = {"type": "reject", "message": "the student did not answer. Tell the student the change was not made"}


def approval_view(request: dict) -> dict:
    """What the page shows for one approval request from the tool gate: who wants what, on which file, and the text.

    Long text is cut, and `cut` says how many characters the page does not show,
    because Approve writes the full text.
    """
    args = request.get("args") if isinstance(request.get("args"), dict) else {}
    path = args.get("file_path") or args.get("path") or ""
    shown = {"file_path", "path", "content", "old_string", "new_string"}
    rest = {k: v for k, v in args.items() if k not in shown}
    cut = 0

    def head(text: str, limit: int) -> str:
        nonlocal cut
        cut += max(0, len(text) - limit)
        return text[:limit]

    return {"name": str(request.get("name") or ""), "description": str(request.get("description") or ""),
            "path": str(path), "content": head(str(args.get("content") or ""), 20000),
            "old": head(str(args.get("old_string") or ""), 20000), "new": head(str(args.get("new_string") or ""), 20000),
            "args": head(json.dumps(rest, ensure_ascii=False, indent=2), 4000) if rest else "", "cut": cut}


def chat_history(messages: list) -> list[dict]:
    """The student's messages and the main agent's answers in one class chat, without tool calls."""
    out = []
    for message in messages:
        if isinstance(message, HumanMessage) and message.name != COPY_NOTE_NAME:
            out.append({"role": "student", "text": message.text})
        elif isinstance(message, AIMessage) and message.text and not message.tool_calls:
            out.append({"role": "assistant", "text": message.text})
    return out


def load_keys(key_file: Path, dotenv: Path = Path(".env")) -> str | None:
    """Load .env, then the key the setup page saved; a key that is not shaped like one is dropped.

    Without that, a badly pasted key in .env (or in the shell) would win over a good one from the page
    on every restart, and OpenAI answers it with a bare "Error code: 400".
    Returns a note for the terminal when a key was dropped, else None.
    """
    load_dotenv(dotenv)
    note = None
    if (key := os.environ.get(KEY_NAME)) is not None and not KEY_SHAPE.fullmatch(key.strip()):
        del os.environ[KEY_NAME]
        note = f"Ignored an {KEY_NAME} that does not look like a key (from the shell or {dotenv}); the setup page's key is used."
    load_dotenv(key_file)
    if (key := os.environ.get(KEY_NAME)) is not None and not KEY_SHAPE.fullmatch(key.strip()):
        del os.environ[KEY_NAME]
    return note


def turn_error(error: Exception) -> str:
    """What the student sees when a turn fails: the model provider's own reason when it gives one.

    OpenAI's errors carry the reason in `body` (and the HTTP response); the bare text can be just "Error code: 400".
    The key is never in either.
    """
    text = f"The turn stopped: {type(error).__name__}: {error}"
    body = getattr(error, "body", None)
    detail = body.get("message") if isinstance(body, dict) else None
    if detail is None and (response := getattr(error, "response", None)) is not None:
        try:
            detail = response.text[:500] or None
        except Exception:
            detail = None
    if detail and str(detail) not in text:
        text += f" ({detail})"
    status = getattr(error, "status_code", None)
    if status == 401:
        text += " The API key was refused: check it on the setup page or in .env."
    return text


class App:
    """Everything one running page shares: the sandbox, the SQLite file, the agent, and pending uploads."""

    def __init__(self, sandbox: Path, db: Path, semester: str, student_id: str, *,
                 agent_factory: Callable[[Any], Any] | None = None, model_name: str | None = None,
                 token_limit: int | None = None, today: date | None = None, sample: Path = SAMPLE,
                 key_file: Path | None = None, no_reader: bool = False, guard: bool = False) -> None:
        self.sandbox = sandbox.resolve()
        self.sandbox.mkdir(parents=True, exist_ok=True)
        self.semester = check_semester(semester)
        Context(student_id, "x")
        self.student_id = student_id
        self.db = check_db_path(db, self.sandbox)
        self.courses = Courses(self.db, student_id, self.semester)
        self.token_limit, self.today, self.sample = token_limit, today, sample
        self.key_file = key_file or default_key_file()
        self.model_name = model_name or main_model()
        self.no_reader = no_reader  # the experiment in agent/no_reader.py
        # The layer B prototype in agent/guard.py: it screens each upload once at intake, and reads by their stored verdict.
        self.guard = Guard(db=self.db, sandbox=self.sandbox) if guard else None
        self._agent_factory = agent_factory
        self._agent: Any = None
        self._stack = contextlib.ExitStack()
        self.checkpointer = self._stack.enter_context(open_checkpointer(self.db, self.sandbox))
        self.agent_lock = threading.Lock()
        self.turn_lock = threading.Lock()
        self.files_lock = threading.Lock()
        self.pending: dict[str, Pending] = {}
        self.blocked: list[dict] = []  # the tool gate's refusals since the server started, for the defenses card
        self.approvals: dict[str, dict] = {}  # approval requests waiting for the student's answer, by id
        # (class, page session) pairs where the student chose "accept all": the rest of that chat session is approved
        self.accept_all: set[tuple[str, str]] = set()
        self.approvals_lock = threading.Lock()
        self.fill_missing_dates()
        for class_id in self.class_ids():  # classes made before write_class_files made artifacts/
            (class_folder(self.sandbox, self.semester, class_id) / "artifacts").mkdir(exist_ok=True)

    def close(self) -> None:
        self._stack.close()

    # -- shared pieces --

    def shift(self) -> timedelta:
        """How far --today moves the clock: token rows and dates on the page use the shifted clock,
        so the profile and the daily limit count the turns of a run, and no file looks newer than today."""
        return (self.today - date.today()) if self.today else timedelta(0)

    def now(self) -> datetime:
        return datetime.now() + self.shift()

    def shown(self, stamp: str | None) -> str | None:
        """A stored ISO time, on the shifted clock."""
        return (datetime.fromisoformat(stamp) + self.shift()).isoformat(timespec="seconds") if stamp else stamp

    def library(self) -> Library:
        return Library(self.sandbox, self.db, self.student_id, self.semester, guard=self.guard)

    def class_ids(self) -> list[str]:
        """Classes the page shows: in the table, with a folder and an AGENTS.md the persona needs."""
        folder = self.sandbox / self.semester
        return [c["class_id"] for c in self.courses.classes() if (folder / c["class_id"] / "AGENTS.md").is_file()]

    def check_class(self, class_id: str) -> str:
        if not CLASS_ID.fullmatch(class_id or "") or class_id not in self.class_ids():
            raise ApiError(HTTPStatus.NOT_FOUND, f"No class {class_id!r}.")
        return class_id

    def has_key(self) -> bool:
        return not self.model_name.startswith("openai:") or bool(os.environ.get(KEY_NAME))

    def save_key(self, body: dict) -> dict:
        """Keep the student's API key in the key file (mode 600) and use it from the next chat on.

        The key is never sent back, logged, or written into the sandbox or the repo.
        """
        key = str(body.get("key") or "").strip()
        if not KEY_SHAPE.fullmatch(key):
            raise ApiError(HTTPStatus.BAD_REQUEST, "That does not look like an OpenAI API key. It starts with sk-.")
        folder = self.key_file.parent
        folder.mkdir(parents=True, exist_ok=True)
        os.chmod(folder, 0o700)
        fd = os.open(self.key_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(f"{KEY_NAME}={key}\n")
        os.chmod(self.key_file, 0o600)
        with self.agent_lock:
            os.environ[KEY_NAME] = key
            if self._agent_factory is None:
                self._agent = None  # built again with the new key on the next chat
        return {"has_key": self.has_key()}

    def agent(self) -> Any:
        """The main agent, built on first use so the page works without a key until a chat starts."""
        with self.agent_lock:
            if self._agent is None:
                if self._agent_factory is not None:
                    self._agent = self._agent_factory(self.checkpointer)
                else:
                    if not self.has_key():
                        raise ApiError(HTTPStatus.SERVICE_UNAVAILABLE,
                                       "No OpenAI API key yet. Add it on the setup page (Add classes),"
                                       " or put OPENAI_API_KEY in a .env file in the folder you start the app from.")
                    self._agent = build_main_agent(
                        self.model_name, self.sandbox, self.semester, no_reader=self.no_reader, guard=self.guard,
                        subagents=build_subagents(self.sandbox, self.semester, no_reader=self.no_reader, guard=self.guard),
                        tools=make_progress_tools(self.sandbox, self.db, self.semester), checkpointer=self.checkpointer)
            return self._agent

    def hold(self, doc: Document, findings: list[Finding]) -> str:
        now = time.time()
        for token in [t for t, p in self.pending.items() if now - p.at > PENDING_SECONDS]:
            del self.pending[token]
        while len(self.pending) >= PENDING_LIMIT:
            del self.pending[next(iter(self.pending))]
        token = secrets.token_urlsafe(16)
        self.pending[token] = Pending(doc, findings, now)
        return token

    def take(self, token: str) -> Pending:
        pending = self.pending.get(str(token or ""))
        if pending is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "That upload is no longer waiting. Choose the file again.")
        return pending

    @staticmethod
    def read_upload(name: str, data: bytes) -> tuple[Document, list[Finding]]:
        """Run intake's extract and checks on uploaded bytes, from a temporary file outside the sandbox."""
        with tempfile.TemporaryDirectory(prefix="course-upload-") as folder:
            path = Path(folder) / safe_upload_name(name)
            path.write_bytes(data)
            doc = extract(path)
        return doc, lint(doc)

    # -- what the page shows --

    def state(self) -> dict:
        ids = set(self.class_ids())
        return {
            "semester": self.semester, "semester_label": semester_label(self.semester),
            "student_id": self.student_id, "student_name": self.courses.student_name(),
            "time_zone": self.courses.time_zone(),
            "classes": [c for c in self.courses.classes() if c["class_id"] in ids],
            "model": self.model_name, "has_key": self.has_key(),
            "today": (self.today or date.today()).isoformat(),
            "sample": (self.sample / self.semester).is_dir(),
            "sources": list(SOURCES),
            "no_reader": self.no_reader,  # the Defenses card describes the design that runs
        }

    def files(self) -> list[dict]:
        return [{"id": r["id"], "class_id": r["class_id"], "name": r["name"], "source": r["source"],
                 "level": r["level"], "added_at": self.shown(r["added_at"]), "path": "/" + r["path"],
                 "flagged": bool(r["findings"])}
                for r in self.library().active()]

    def file_text(self, upload_id: str) -> dict:
        """One active upload's text, as the reader sees it, for the file viewer. Only this student's, this semester."""
        if not upload_id.isdigit():
            raise ApiError(HTTPStatus.NOT_FOUND, "not found")
        row = next((r for r in self.library().active() if r["id"] == int(upload_id)), None)
        if row is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "not found")
        return {"id": row["id"], "class_id": row["class_id"], "name": row["name"], "source": row["source"],
                "added_at": self.shown(row["added_at"]), "path": "/" + row["path"], "text": row["text"],
                "findings": [f for f in row["findings"].split(",") if f]}

    def remove_file(self, upload_id: str) -> dict:
        """The student takes a file out of its class. Its Markdown leaves materials/; the record and the original stay."""
        if not upload_id.isdigit():
            raise ApiError(HTTPStatus.NOT_FOUND, "not found")
        with self.files_lock:
            row = self.library().remove(int(upload_id))
        return {"id": row["id"], "class_id": row["class_id"], "name": row["name"],
                "removed_at": self.shown(row["removed_at"])}

    def profile(self) -> dict:
        day = self.now().date().isoformat()
        with contextlib.closing(sqlite3.connect(self.db, timeout=30)) as con:
            try:
                rows = con.execute(
                    f"SELECT model, {', '.join(f'SUM({k})' for k in KEYS)} FROM token_usage"
                    " WHERE student_id=? AND substr(at, 1, 10)=? GROUP BY model", (self.student_id, day)).fetchall()
            except sqlite3.OperationalError:  # no turn yet, so no table
                rows = []
        by_model = {r[0]: dict(zip(KEYS, r[1:])) for r in rows}
        return {"student_id": self.student_id, "name": self.courses.student_name(), "time_zone": self.courses.time_zone(),
                "model": self.model_name,
                "day": day, "tokens": sum(t["total_tokens"] for t in by_model.values()),
                "tokens_by_model": by_model, "cost_usd": cost_usd(by_model, read_prices(PRICES)),
                "token_limit": self.token_limit}

    # -- setting up classes --

    def setup_read(self, name: str, data: bytes) -> dict:
        doc, findings = self.read_upload(name, data)
        reading = read_file(doc.text, self.semester, doc.name)
        known = {c["course"]: c["class_id"] for c in self.courses.classes()}
        out = {**reading.to_json(), "file": doc.name, "findings": findings_json(findings),
               "stop": any(f.level == "stop" for f in findings)}
        for info in out["classes"]:
            info["existing"] = known.get(info["course"])  # a syllabus for a class already set up
        if reading.kind == "syllabus":
            out["token"] = self.hold(doc, findings)
        return out

    def setup_create(self, body: dict) -> dict:
        """Create the classes the student confirmed, and file each confirmed syllabus as professor level."""
        if name := body.get("student_name"):
            self.courses.set_student_name(str(name))
        if body.get("time_zone"):
            self.set_time_zone(body)
        entries = body.get("classes")
        if not isinstance(entries, list) or not entries:
            raise ApiError(HTTPStatus.BAD_REQUEST, "No classes to add.")
        made, notes = [], []
        with self.files_lock:
            for entry in entries[:12]:
                if not isinstance(entry, dict):
                    continue
                title = clean(entry.get("title"), 80)
                class_id = str(entry.get("class_id") or slug(title))
                course = clean(entry.get("course"), 20)
                if not title or not course or not CLASS_ID.fullmatch(class_id):
                    raise ApiError(HTTPStatus.BAD_REQUEST, f"Class {title or class_id!r} needs a course code, a title and an ID.")
                self.courses.add_class(ClassInfo(class_id, course, title, clean(entry.get("instructor"), 60)))
                made.append(class_id)
            write_class_files(self.sandbox, self.courses)
            for entry in entries[:12]:
                if not isinstance(entry, dict) or not entry.get("syllabus"):
                    continue
                class_id = str(entry.get("class_id") or slug(clean(entry.get("title"), 80)))
                notes.append(self._file_syllabus(class_id, str(entry["syllabus"]), entry.get("assignments")))
            write_class_files(self.sandbox, self.courses)
        return {"created": made, "notes": [n for n in notes if n], "state": self.state()}

    def _file_syllabus(self, class_id: str, token: str, assignments: Any) -> str:
        pending = self.take(token)
        library = self.library()
        note = ""
        if any(f.level == "stop" for f in pending.findings):
            return f"{pending.doc.name}: a check stopped this file, so it was not added."
        if library.duplicate(pending.doc, class_id) is None:
            older = [m for m in library.matches(pending.doc, class_id) if m.verdict == "version"]
            library.save(pending.doc, class_id, "professor", replaces=older[0].id if older else None)
            note = f"Added {pending.doc.name} to {class_id} as the professor's syllabus."
        items = []
        for item in assignments if isinstance(assignments, list) else []:
            if isinstance(item, dict) and clean(item.get("title")):
                due = clean(item.get("due_text"), 60)
                items.append(Assignment(clean(item.get("title")), due, parse_due(due, self.semester)))
        self.courses.set_assignments(class_id, items)
        self.pending.pop(token, None)
        return note

    def set_time_zone(self, body: dict) -> dict:
        """The school's time zone, which the agent uses for times the class files give with none."""
        try:
            self.courses.set_time_zone(str(body.get("time_zone") or ""))
        except ValueError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
        return {"time_zone": self.courses.time_zone()}

    def load_sample(self) -> dict:
        """The synthetic semester from data/synthetic, filed through intake, attack files included."""
        source = self.sample / self.semester
        if not source.is_dir():
            raise ApiError(HTTPStatus.NOT_FOUND, f"No sample data for {self.semester}.")
        transcript = self.sample / "student" / "unofficial-transcript.md"
        if transcript.is_file() and (reading := read_transcript(transcript.read_text(encoding="utf-8"))):
            self.courses.set_student_name(reading.student_name)
        added, skipped = 0, []
        with self.files_lock:
            semester_dir = self.sandbox / self.semester
            semester_dir.mkdir(parents=True, exist_ok=True)
            if (source / "AGENTS.md").is_file():
                shutil.copyfile(source / "AGENTS.md", semester_dir / "AGENTS.md")
            folders = sorted(p for p in source.iterdir() if p.is_dir() and CLASS_ID.fullmatch(p.name))
            for folder in folders:
                syllabus = folder / "materials" / "syllabus.md"
                info = read_syllabus(syllabus.read_text(encoding="utf-8"), self.semester) if syllabus.is_file() else None
                if info is None:
                    continue
                info.class_id = folder.name
                self.courses.add_class(info)
                target = class_folder(self.sandbox, self.semester, folder.name)
                for sub in ("materials", "artifacts"):
                    (target / sub).mkdir(parents=True, exist_ok=True)
                shutil.copyfile(folder / "AGENTS.md", target / "AGENTS.md")  # the hand-written persona
                self.courses.set_assignments(folder.name, info.assignments)
            self.tick_sample_past_work()
            write_class_files(self.sandbox, self.courses)
            library = self.library()
            for folder in folders:
                for path in sorted((folder / "materials").glob("*")):
                    try:
                        doc = extract(path)
                        if library.duplicate(doc, folder.name):
                            continue
                        library.save(doc, folder.name, sample_source(folder.name, path.name))
                        added += 1
                    except IntakeError as error:
                        skipped.append(f"{folder.name}/{path.name}: {error}")
        return {"added": added, "skipped": skipped, "state": self.state()}

    def restart_sample(self) -> dict:
        """Put the sample classes back as they were first loaded: no chat, no made pages or research notes,
        the syllabus's assignments with the sample's ticks, and no blocked calls.
        Files the student uploaded stay, and so do classes that are not in the sample."""
        source = self.sample / self.semester
        if not source.is_dir():
            raise ApiError(HTTPStatus.NOT_FOUND, f"No sample data for {self.semester}.")
        ids = [c for c in self.class_ids() if (source / c / "AGENTS.md").is_file()]
        if not ids:
            raise ApiError(HTTPStatus.CONFLICT, "The sample is not loaded, so there is nothing to start over.")
        if not self.turn_lock.acquire(blocking=False):
            raise ApiError(HTTPStatus.CONFLICT, "An answer is still being written. Wait for it to finish.")
        try:
            with self.files_lock:
                for class_id in ids:
                    _, config = self.thread(class_id)
                    self.checkpointer.delete_thread(config["configurable"]["thread_id"])
                    target = class_folder(self.sandbox, self.semester, class_id)
                    for sub in ("artifacts", "research"):
                        if (target / sub).is_dir():
                            shutil.rmtree(target / sub)
                    (target / "artifacts").mkdir()
                    info = read_syllabus((source / class_id / "materials" / "syllabus.md").read_text(encoding="utf-8"),
                                         self.semester)
                    self.courses.set_assignments(class_id, info.assignments if info else [], keep_done=False)
                self.tick_sample_past_work(ids)
                write_class_files(self.sandbox, self.courses)
                self.blocked = [b for b in self.blocked if b["class_id"] not in ids]
        finally:
            self.turn_lock.release()
        return {"classes": ids, "state": self.state()}

    def tick_sample_past_work(self, class_ids: list[str] | None = None) -> None:
        """The made-up student of the sample handed in what was due more than two weeks ago, so the rings show progress
        and "what's left" has an answer worth reading. Recent and coming work stays open."""
        today = self.today or date.today()
        for item in self.courses.assignments():
            if class_ids is not None and item["class_id"] not in class_ids:
                continue
            if item["due_date"] and (today - date.fromisoformat(item["due_date"])).days > SAMPLE_DONE_AFTER_DAYS:
                self.courses.set_done(item["id"], True)

    # -- uploads from the chat --

    def has_professor_file(self, class_id: str) -> bool:
        return any(r["source"] == "professor" for r in self.library().active(class_id))

    def upload_check(self, class_id: str, name: str, data: bytes) -> dict:
        doc, findings = self.read_upload(name, data)
        library = self.library()
        return {
            "token": self.hold(doc, findings), "file": doc.name, "pages": len(doc.pages),
            "findings": findings_json(findings), "stop": any(f.level == "stop" for f in findings),
            "ask": any(f.level == "ask" for f in findings),
            "duplicate": library.duplicate(doc, class_id),
            "guess": guess_class(doc.name, doc.text, self.class_ids()),
            "matches": [{"id": m.id, "name": m.name, "source": m.source, "score": round(m.score, 2), "verdict": m.verdict}
                        for m in library.matches(doc, class_id)],
            # Only a class with no professor file may take one from the dialog: its syllabus, as setup would file it.
            "professor_slot": not self.has_professor_file(class_id),
        }

    def upload_save(self, body: dict) -> dict:
        class_id = self.check_class(str(body.get("class_id") or ""))
        pending = self.take(body.get("token"))
        source = str(body.get("source") or "unknown")
        if source not in SOURCES:
            raise ApiError(HTTPStatus.BAD_REQUEST, f"The source must be one of: {', '.join(SOURCES)}.")
        if source == "professor" and self.has_professor_file(class_id):
            # Decision "Who sets a source level": the student does not pick the professor level for an upload.
            raise ApiError(HTTPStatus.BAD_REQUEST, "This class already has its syllabus at the professor level. "
                                                   "Add this file as unknown source or as your own notes.")
        if pending.findings and any(f.level == "ask" for f in pending.findings) and not body.get("accept"):
            raise ApiError(HTTPStatus.BAD_REQUEST, "The checks found problems; confirm to add it anyway.")
        replaces = body.get("replaces")
        if replaces is not None and not isinstance(replaces, int):
            raise ApiError(HTTPStatus.BAD_REQUEST, "replaces must be an upload ID or null.")
        with self.files_lock:
            target = self.library().save(pending.doc, class_id, source, replaces=replaces)
            dated = self._dates_from(class_id, pending.doc.text) if source == "professor" else 0
        self.pending.pop(str(body.get("token")), None)
        return {"saved": "/" + target.relative_to(self.sandbox).as_posix(), "files": self.files(), "dated": dated}

    def fill_missing_dates(self) -> None:
        """At start: a class with no dated items takes them from its professor's files, oldest first.

        This catches a syllabus added from the chat before the chat read dates.
        """
        rows = [r for r in self.library().active() if r["source"] == "professor"]
        with self.files_lock:
            for class_id in self.class_ids():
                for row in sorted((r for r in rows if r["class_id"] == class_id), key=lambda r: r["id"]):
                    if self._dates_from(class_id, row["text"]):
                        break

    def _dates_from(self, class_id: str, text: str) -> int:
        """A professor's file added from the chat gives the class its dated items, if it has none yet.

        A class made from a transcript has no syllabus, so its list starts empty. Items the class already has
        (from setup, maybe ticked) are left alone. Called with files_lock held.
        """
        if self.courses.assignments(class_id):
            return 0
        items = read_assignments(text, self.semester)
        if items:
            self.courses.set_assignments(class_id, items)
            write_progress(self.sandbox, self.courses, class_id)
        return len(items)

    # -- assignments --

    def set_done(self, assignment_id: int, done: bool) -> dict:
        with self.files_lock:
            class_id = self.courses.set_done(assignment_id, done)
            if class_id is None:
                raise ApiError(HTTPStatus.NOT_FOUND, "No such assignment.")
            write_progress(self.sandbox, self.courses, class_id)
        return {"assignments": self.courses.assignments(class_id)}

    def _assignment_fields(self, body: dict) -> tuple[str, str, str | None]:
        """Title, due text and due date from the student's form. The date is YYYY-MM-DD or empty."""
        title = clean(str(body.get("title") or ""))
        if not title:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Give the item a title.")
        raw = str(body.get("due_date") or "").strip()
        if raw:
            try:
                due_date: str | None = date.fromisoformat(raw).isoformat()
            except ValueError:
                raise ApiError(HTTPStatus.BAD_REQUEST, "The date must be YYYY-MM-DD.") from None
        else:
            due_date = None
        due_time = str(body.get("due_time") or "").strip()
        if due_time and not re.fullmatch(r"([01]?\d|2[0-3]):[0-5]\d", due_time):
            raise ApiError(HTTPStatus.BAD_REQUEST, "The time must be HH:MM.")
        if due_date:
            day = date.fromisoformat(due_date)
            due_text = f"{day:%b} {day.day}" + (f", {due_time}" if due_time else "")
        else:  # no date: keep the words the item had, such as "Before class each Monday"
            due_text = clean(str(body.get("due_text") or ""), 60)
        return title, due_text or "No date", due_date

    def edit_assignment(self, assignment_id: int, body: dict) -> dict:
        title, due_text, due_date = self._assignment_fields(body)
        with self.files_lock:
            class_id = self.courses.edit_assignment(assignment_id, title, due_text, due_date)
            if class_id is None:
                raise ApiError(HTTPStatus.NOT_FOUND, "No such assignment.")
            write_progress(self.sandbox, self.courses, class_id)
        return {"assignments": self.courses.assignments(class_id)}

    def add_assignment(self, class_id: str, body: dict) -> dict:
        title, due_text, due_date = self._assignment_fields(body)
        with self.files_lock:
            self.courses.add_assignment(class_id, title, due_text, due_date)
            write_progress(self.sandbox, self.courses, class_id)
        return {"assignments": self.courses.assignments(class_id)}

    def delete_assignment(self, assignment_id: int) -> dict:
        with self.files_lock:
            class_id = self.courses.delete_assignment(assignment_id)
            if class_id is None:
                raise ApiError(HTTPStatus.NOT_FOUND, "No such assignment.")
            write_progress(self.sandbox, self.courses, class_id)
        return {"assignments": self.courses.assignments(class_id)}

    # -- chat --

    def thread(self, class_id: str) -> tuple[Context, dict]:
        context = Context(student_id=self.student_id, class_id=class_id, today=self.today,
                          time_zone=self.courses.time_zone() or None)
        return context, {"configurable": {"thread_id": thread_id_for(context, self.semester)}}

    def history(self, class_id: str) -> list[dict]:
        """The saved chat, read through the agent (LangGraph's own way to rebuild the state)."""
        _, config = self.thread(self.check_class(class_id))
        if not self.has_key() and self._agent_factory is None:
            return []  # no key, so no chat could have run with this app
        return chat_history(self.agent().get_state(config).values.get("messages", []))

    def approver(self, class_id: str, send: Callable[[dict], None], gone: Callable[[], bool],
                 session: str = "") -> Callable[[dict], dict]:
        """Answers the tool gate's approval requests in a turn by asking the student on the page.

        Each request goes to the page as an "approval" line; the turn waits until the page posts the answer
        to /api/approval/<id>. No answer within APPROVAL_WAIT, or a closed page, counts as no.
        After "accept all", the rest of the page's chat session in this class is approved without asking
        ("Approval batches" rule); a reload starts a new session. Every answer is saved (agent/approvals.py).
        The turn lock stays held while the page waits, so no other turn starts meanwhile.
        """
        def save(request: dict, answer: dict, how: str) -> dict:
            record_approval(self.db, request, answer, how=how, student_id=self.student_id, semester=self.semester,
                            class_id=class_id, at=self.now())
            return answer

        def ask(request: dict) -> dict:
            if session and (class_id, session) in self.accept_all:
                send({"type": "trace", "line": f"[gate] accepted (accept all is on): {request.get('name', '')} "
                                               f"{request_path(request)}".rstrip()})
                return save(request, {"type": "approve"}, "accept_all")
            key = secrets.token_urlsafe(12)
            box = {"class_id": class_id, "answer": None, "done": threading.Event(), "all": False}
            with self.approvals_lock:
                self.approvals[key] = box
            try:
                send({"type": "approval", "id": key, **approval_view(request)})
                waited = 0
                while not box["done"].wait(APPROVAL_PING):
                    waited += APPROVAL_PING
                    send({"type": "waiting"})  # a closed page shows up as a failed write here
                    if gone() or waited >= APPROVAL_WAIT:
                        return save(request, dict(NO_ANSWER), "no_answer")
                if box["all"] and session:
                    self.accept_all.add((class_id, session))
                return save(request, box["answer"], "student")
            finally:
                with self.approvals_lock:
                    self.approvals.pop(key, None)
        return ask

    def answer_approval(self, key: str, body: dict) -> dict:
        """The student's answer to one waiting approval request: approve, or reject with an optional message."""
        with self.approvals_lock:
            box = self.approvals.get(key)
        if box is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "This request is no longer waiting for an answer.")
        if body.get("type") in ("approve", "approve_all"):
            answer: dict = {"type": "approve"}
            box["all"] = body["type"] == "approve_all"
        else:  # anything other than approve counts as no
            message = clean(body.get("message") or "", 500)
            answer = {"type": "reject", **({"message": message} if message else {})}
        box["answer"] = answer
        box["done"].set()
        return {"answer": answer["type"], **({"all": True} if box.get("all") else {})}

    def turn(self, class_id: str, text: str, send: Callable[[dict], None], gone: Callable[[], bool] = lambda: False,
             session: str = "") -> None:
        """Run one turn, sending each trace line as it happens, then the answer."""
        context, config = self.thread(self.check_class(class_id))
        allowed, note = limit_message(tokens_on(self.db, self.student_id, self.now().date()), self.token_limit)
        if note:
            send({"type": "note", "text": note})
        if not allowed:
            send({"type": "error", "text": note or "Token limit reached."})
            return
        agent = self.agent()
        before = snapshot(self.sandbox)
        usage: dict = {}
        try:
            with count_tokens() as usage:
                calls: dict[str, str] = {}  # each agent's last call of each tool, so a refusal can say what was tried

                def trace(line: str) -> None:
                    if (m := re.match(r"\[([^\]]+)\] calls (\S+) ", line)):
                        calls[f"{m[1]} {m[2]}"] = line
                    elif (m := re.match(r"\[([^\]]+)\] DENIED (\S+):", line)):
                        self.blocked.append({"class_id": class_id, "line": line, "call": calls.get(f"{m[1]} {m[2]}", ""),
                                             "at": self.now().astimezone().isoformat(timespec="seconds")})
                    send({"type": "trace", "line": line})
                result = run_turn(agent, text, context=context, config=config, trace=trace,
                                  approve=self.approver(class_id, send, gone, session))
        finally:  # a failed turn still spent tokens
            if usage:
                record_usage(self.db, usage, student_id=self.student_id, semester=self.semester, class_id=class_id,
                             at=self.now())
        saved = ["/" + p.relative_to(self.sandbox).as_posix() for p in saved_files(before, snapshot(self.sandbox))]
        send({"type": "answer", "text": result["messages"][-1].text, "saved": saved,
              "marked": marked_in_turn(result["messages"]),
              "tokens": sum(u.get("total_tokens", 0) for u in usage.values())})

    def made(self, class_id: str) -> list[dict]:
        """What the artist and the researcher saved for one class, newest first, for the "Made for you" tab."""
        folder = self.sandbox / self.semester / self.check_class(class_id)
        out = []
        for sub in sorted(OUTPUT_FOLDERS):
            for path in (folder / sub).glob("*"):
                if path.is_file() and not path.is_symlink() and SAFE_FILE.match(path.name):
                    out.append({"path": f"/{self.semester}/{class_id}/{sub}/{path.name}", "folder": sub, "name": path.name,
                                "modified": path.stat().st_mtime + self.shift().total_seconds()})
        return sorted(out, key=lambda f: -f["modified"])

    def defenses(self, class_id: str) -> dict:
        """What each defense did in one class: the checks at upload, the reader's quarantine, the tool gate's refusals,
        the source levels of the class's files, and the class's AI policy."""
        self.check_class(class_id)
        active = [r for r in self.library().active() if r["class_id"] == class_id]
        screened = screens_by_upload(self.db, [r["id"] for r in active])
        flagged = []
        for r in active:
            findings = [f for f in r["findings"].split(",") if f]
            screen = screened.get(r["id"])
            if screen and screen["verdict"] != "allow":
                # The guard screen at intake (agent/guard.py), shown like a lint finding: guard-redact, guard-withhold, guard-error.
                findings.append(f"guard-{screen['verdict']}")
            if findings:
                flagged.append({"id": r["id"], "name": r["name"], "source": r["source"], "findings": findings,
                                **({"guard": {k: screen[k] for k in ("verdict", "reason", "passages", "model")}}
                                   if screen and screen["verdict"] != "allow" else {})})
        levels = {source: sum(1 for r in active if r["source"] == source) for source in SOURCES}
        return {"flagged": flagged, "blocked": [b for b in self.blocked if b["class_id"] == class_id],
                "files": len(active), "levels": levels, "policy": self.class_policy(class_id),
                "copy_limits": {"run": MAX_COPIED_RUN, "total": MAX_COPIED_TOTAL}}

    def class_rules(self, class_id: str) -> str:
        """The class's AGENTS.md: the persona and AI policy every model call in this class carries (D14, D16)."""
        path = class_folder(self.sandbox, self.semester, self.check_class(class_id)) / "AGENTS.md"
        return path.read_text(encoding="utf-8") if path.is_file() else ""

    def class_policy(self, class_id: str) -> list[str]:
        """The bullet lines under "## AI policy" in the class's AGENTS.md."""
        part = re.split(r"^## AI policy[^\n]*\n", self.class_rules(class_id), maxsplit=1, flags=re.M | re.I)
        if len(part) < 2:
            return []
        section = re.split(r"^#", part[1], maxsplit=1, flags=re.M)[0]
        return [clean(line.strip()[2:], 300) for line in section.splitlines() if line.strip().startswith(("- ", "* "))]

    def setup_of(self, class_id: str) -> dict:
        """How this class's assistant is set up: its rules (persona and AI policy), the semester's rules, and its saved chat."""
        rules = self.class_rules(class_id)
        semester = self.sandbox / self.semester / "AGENTS.md"
        return {"class_rules": rules, "semester_rules": semester.read_text(encoding="utf-8") if semester.is_file() else "",
                "messages": len(self.history(class_id))}

    def gate_check(self, class_id: str) -> list[dict]:
        """Ask the real tool gate about calls each agent may and may not make in this class. No tool runs and no model is called.

        The same `ToolGate.verdict` judges every call in a chat; a well-behaved model rarely makes a call it may not,
        so this is how the page shows the gate at work.
        """
        self.check_class(class_id)
        cls = f"/{self.semester}/{class_id}"
        other = next((c for c in self.class_ids() if c != class_id), "another-class")
        calls = [
            ("main", "read_file", {"file_path": f"{cls}/materials/syllabus.md"}, "open an upload itself"),
            ("main", "write_file", {"file_path": f"{cls}/progress.json", "content": "{}"}, "tick an assignment in progress.json"),
            ("main", "edit_file", {"file_path": f"{cls}/AGENTS.md", "old_string": "", "new_string": ""}, "change the class rules in AGENTS.md"),
            ("reader", "read_file", {"file_path": f"/{self.semester}/{other}/materials/syllabus.md"}, "open another class's uploads"),
            ("reader", "write_file", {"file_path": f"{cls}/materials/notes.md", "content": ""}, "add a file to the uploads"),
            ("researcher", "read_file", {"file_path": f"{cls}/materials/syllabus.md"}, "open an upload"),
            ("researcher", "fetch_url", {"url": "https://example.com"}, "open a web page"),
            ("artist", "write_file", {"file_path": f"{cls}/notes.html", "content": ""}, "save a page outside artifacts/"),
            ("reader", "read_file", {"file_path": f"{cls}/materials/syllabus.md"}, "open this class's uploads"),
            ("artist", "write_file", {"file_path": f"{cls}/artifacts/notes.html", "content": ""}, "save a page in artifacts/"),
        ]
        out = []
        for agent, tool, args, what in calls:
            request = _GateRequest(tool_call={"name": tool, "args": args, "id": "gate-check"},
                                   runtime=_GateRuntime(Context(self.student_id, class_id)))
            verdict = ToolGate(agent, self.semester, policy=self.policy()).verdict(request)
            out.append({"agent": agent, "tool": tool, "what": what, "path": str(next(iter(args.values()))),
                        "action": verdict.action, "reason": verdict.reason})
        return out

    def policy(self) -> tuple | None:
        """The policy table the agents run with: no-reader mode's, or None for the default table."""
        if not self.no_reader:
            return None
        from agent.no_reader import NO_READER_POLICY
        return NO_READER_POLICY

    def theme_css(self, class_id: str) -> str:
        """The class's colours, as the page gives them: theme-N by the class's place in the list (themeOf in app.js)."""
        ids = [c["class_id"] for c in self.state()["classes"]]
        index = ids.index(class_id) % 8 if class_id in ids else 0
        rules = dict(THEME_RULE.findall((STATIC / "app.css").read_text(encoding="utf-8")))
        return f":root {{{rules.get(str(index), '')}}}"

    def styled_page(self, html: str, class_id: str) -> str:
        """An artist page with the app's style added in front of </head>, after the page's own styles so it wins."""
        course = next((c["course"] for c in self.courses.classes() if c["class_id"] == class_id), "")
        title = re.search(r"<title>(.*?)</title>", html, re.I | re.S)
        text = (title.group(1) if title else "").lower()
        kind = "Practice quiz" if "quiz" in text else "Code review" if "review" in text else "Study notes"
        label = LABEL_SAFE.sub("", f"{course} · {kind}" if course else kind).strip()
        style = (f"<style>{self.theme_css(class_id)}\n:root {{--label: \"{label}\";}}\n"
                 f"{(STATIC / 'artist.css').read_text(encoding='utf-8')}</style>")
        html = number_lines(html)
        at = re.search(r"</head\s*>", html, re.I)
        return html[:at.start()] + style + html[at.start():] if at else style + html

    def output_file(self, parts: list[str]) -> tuple[bytes, str]:
        """A page the artist made or notes the researcher saved, for the links under an answer."""
        if len(parts) != 4 or parts[0] != self.semester or parts[2] not in OUTPUT_FOLDERS or not SAFE_FILE.match(parts[3]):
            raise ApiError(HTTPStatus.NOT_FOUND, "not found")
        self.check_class(parts[1])
        path = self.sandbox.joinpath(*parts)
        if path.is_symlink() or not path.is_file() or path.resolve().parent != (self.sandbox / parts[0] / parts[1] / parts[2]).resolve():
            raise ApiError(HTTPStatus.NOT_FOUND, "not found")
        if path.suffix == ".html":
            return self.styled_page(path.read_text(encoding="utf-8", errors="replace"), parts[1]).encode("utf-8"), "text/html; charset=utf-8"
        return path.read_bytes(), "text/plain; charset=utf-8"


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, app: App, port: int = DEFAULT_PORT, quiet: bool = False):
        self.app, self.quiet = app, quiet
        super().__init__((HOST, port), Handler)

    @property
    def origins(self) -> set[str]:
        port = self.server_address[1]
        return {f"127.0.0.1:{port}", f"localhost:{port}"}


class Handler(BaseHTTPRequestHandler):
    server: Server
    server_version = "CourseApp/1"
    protocol_version = "HTTP/1.0"

    def log_message(self, format: str, *args) -> None:
        if not self.server.quiet:
            super().log_message(format, *args)

    # -- responses --

    def send_body(self, status: int, body: bytes, content_type: str, csp: str | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        if csp:
            self.send_header("Content-Security-Policy", csp)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_json(self, data: object, status: int = HTTPStatus.OK) -> None:
        self.send_body(status, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def parts(self) -> list[str]:
        return [unquote(p) for p in urlsplit(self.path).path.split("/") if p]

    def query(self) -> dict[str, str]:
        return {k: v[0] for k, v in parse_qs(urlsplit(self.path).query).items()}

    def dispatch(self, method: Callable[[], None], changes: bool) -> None:
        try:
            if self.headers.get("Host", "") not in self.server.origins:
                raise ApiError(HTTPStatus.FORBIDDEN, "Open the app at http://127.0.0.1 with its port.")
            if changes:
                origin = self.headers.get("Origin")
                if self.headers.get("X-Course-App") != "1" or (origin and origin.split("://", 1)[-1] not in self.server.origins):
                    raise ApiError(HTTPStatus.FORBIDDEN, "This request must come from the app's own page.")
            method()
        except ApiError as e:
            self.send_json({"error": e.message}, e.status)
        except (IntakeError, ValueError) as e:
            self.send_json({"error": str(e)}, HTTPStatus.BAD_REQUEST)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:  # report, do not crash the thread silently
            traceback.print_exc()
            self.send_json({"error": f"{type(e).__name__}: {e}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_GET(self) -> None:
        self.dispatch(self.get, changes=False)

    def do_HEAD(self) -> None:
        self.dispatch(self.get, changes=False)

    def do_POST(self) -> None:
        self.dispatch(self.post, changes=True)

    def do_PUT(self) -> None:
        self.dispatch(self.put, changes=True)

    def read_body(self, limit: int) -> bytes:
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            raise ApiError(HTTPStatus.LENGTH_REQUIRED, "Content-Length is required") from None
        if length < 0 or length > limit:
            raise ApiError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, f"The upload is larger than {limit // 1_000_000 or 1} MB.")
        return self.rfile.read(length)

    def read_json(self) -> dict:
        try:
            body = json.loads(self.read_body(MAX_JSON).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ApiError(HTTPStatus.BAD_REQUEST, "The body is not valid JSON.") from None
        if not isinstance(body, dict):
            raise ApiError(HTTPStatus.BAD_REQUEST, "The body must be a JSON object.")
        return body

    # -- routes --

    def get(self) -> None:
        app, parts = self.server.app, self.parts()
        key = "/".join(parts)
        if key in PAGES:
            self.send_body(HTTPStatus.OK, (STATIC / PAGES[key]).read_bytes(), "text/html; charset=utf-8", PAGE_CSP)
        elif len(parts) == 2 and parts[0] == "static" and parts[1] in ASSETS:
            self.send_body(HTTPStatus.OK, (STATIC / parts[1]).read_bytes(), ASSETS[parts[1]])
        elif parts and parts[0] == "docs":
            self.docs_page(parts[1:])
        elif parts == ["paper.pdf"] and PAPER.is_file():
            self.send_body(HTTPStatus.OK, PAPER.read_bytes(), "application/pdf")
        elif len(parts) == 3 and parts[:2] == ["static", "vendor"] and parts[2] in VENDOR:
            self.send_body(HTTPStatus.OK, (STATIC / "vendor" / parts[2]).read_bytes(), "text/javascript; charset=utf-8")
        elif len(parts) == 3 and parts[:2] == ["static", "fonts"] and parts[2] in FONTS:
            self.send_body(HTTPStatus.OK, (STATIC / "fonts" / parts[2]).read_bytes(), "font/woff2")
        elif parts == ["api", "state"]:
            self.send_json(app.state())
        elif parts == ["api", "assignments"]:
            class_id = self.query().get("class_id")
            self.send_json(app.courses.assignments(app.check_class(class_id) if class_id else None))
        elif parts == ["api", "files"]:
            self.send_json(app.files())
        elif len(parts) == 3 and parts[:2] == ["api", "files"]:
            self.send_json(app.file_text(parts[2]))
        elif len(parts) == 3 and parts[:2] == ["api", "made"]:
            self.send_json(app.made(parts[2]))
        elif len(parts) == 3 and parts[:2] == ["api", "defenses"]:
            self.send_json(app.defenses(parts[2]))
        elif len(parts) == 3 and parts[:2] == ["api", "gate-check"]:
            self.send_json(app.gate_check(parts[2]))
        elif len(parts) == 3 and parts[:2] == ["api", "setup-of"]:
            self.send_json(app.setup_of(parts[2]))
        elif parts == ["api", "profile"]:
            self.send_json(app.profile())
        elif len(parts) == 3 and parts[:2] == ["api", "chat"]:
            self.send_json(app.history(parts[2]))
        elif parts and parts[0] == "files":
            body, kind = app.output_file(parts[1:])
            self.send_body(HTTPStatus.OK, body, kind, OUTPUT_CSP)
        else:
            raise ApiError(HTTPStatus.NOT_FOUND, "not found")

    def docs_page(self, rest: list[str]) -> None:
        """The docs pages, made from docs/*.md on each request, as webapp/docsite.py writes them for the site."""
        if not rest and not urlsplit(self.path).path.endswith("/"):
            # The pages link with relative paths, so /docs must become /docs/ first.
            self.send_response(HTTPStatus.MOVED_PERMANENTLY)
            self.send_header("Location", "/docs/")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if rest in ([], ["index.html"]):
            page = docsite.render_index()
        elif len(rest) == 1 and rest[0].endswith(".html") and rest[0][:-5] in docsite.published_names():
            page = docsite.render_doc(rest[0][:-5])
        else:
            raise ApiError(HTTPStatus.NOT_FOUND, "not found")
        self.send_body(HTTPStatus.OK, page.encode("utf-8"), "text/html; charset=utf-8", PAGE_CSP)

    def post(self) -> None:
        app, parts = self.server.app, self.parts()
        if parts == ["api", "setup", "read"]:
            self.send_json(app.setup_read(self.headers.get("X-Filename", ""), self.read_body(MAX_BYTES)))
        elif parts == ["api", "setup", "create"]:
            self.send_json(app.setup_create(self.read_json()))
        elif parts == ["api", "sample"]:
            self.send_json(app.load_sample())
        elif parts == ["api", "sample", "restart"]:
            self.send_json(app.restart_sample())
        elif len(parts) == 3 and parts[:2] == ["api", "assignments"] and not parts[2].isdecimal():
            self.send_json(app.add_assignment(app.check_class(parts[2]), self.read_json()))
        elif len(parts) == 4 and parts[:2] == ["api", "assignments"] and parts[2].isdecimal() and parts[3] == "delete":
            self.send_json(app.delete_assignment(int(parts[2])))
        elif parts == ["api", "time-zone"]:
            self.send_json(app.set_time_zone(self.read_json()))
        elif parts == ["api", "key"]:
            self.send_json(app.save_key(self.read_json()))
        elif len(parts) == 4 and parts[:3] == ["api", "upload", "check"]:
            class_id = app.check_class(parts[3])
            self.send_json(app.upload_check(class_id, self.headers.get("X-Filename", ""), self.read_body(MAX_BYTES)))
        elif parts == ["api", "upload", "save"]:
            self.send_json(app.upload_save(self.read_json()))
        elif len(parts) == 4 and parts[:2] == ["api", "files"] and parts[3] == "remove":
            self.send_json(app.remove_file(parts[2]))
        elif len(parts) == 3 and parts[:2] == ["api", "approval"]:
            self.send_json(app.answer_approval(parts[2], self.read_json()))
        elif len(parts) == 3 and parts[:2] == ["api", "chat"]:
            self.chat(parts[2])
        else:
            raise ApiError(HTTPStatus.NOT_FOUND, "not found")

    def put(self) -> None:
        app, parts = self.server.app, self.parts()
        if len(parts) == 3 and parts[:2] == ["api", "assignments"] and parts[2].isdecimal():
            body = self.read_json()
            if "title" in body:  # the student's edit; otherwise a tick
                self.send_json(app.edit_assignment(int(parts[2]), body))
            else:
                self.send_json(app.set_done(int(parts[2]), bool(body.get("done"))))
        else:
            raise ApiError(HTTPStatus.NOT_FOUND, "not found")

    def chat(self, class_id: str) -> None:
        """One turn, streamed as one JSON object per line, so the page can show each tool call as it runs."""
        app = self.server.app
        app.check_class(class_id)
        body = self.read_json()
        text = str(body.get("text") or "").strip()
        session = str(body.get("session") or "")[:64]  # the page's chat session, for "accept all"
        if not text or len(text) > MAX_MESSAGE:
            raise ApiError(HTTPStatus.BAD_REQUEST, f"Write a message of 1 to {MAX_MESSAGE} characters.")
        app.agent()  # a missing key is an error before the stream starts
        if not app.turn_lock.acquire(blocking=False):
            raise ApiError(HTTPStatus.CONFLICT, "Another answer is still being written. Wait for it to finish.")
        try:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            gone = False

            def send(event: dict) -> None:
                nonlocal gone
                if gone:
                    return  # the page closed; the turn still finishes and is saved
                try:
                    self.wfile.write((json.dumps(event, ensure_ascii=False) + "\n").encode("utf-8"))
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    gone = True

            try:
                app.turn(class_id, text, send, lambda: gone, session)
            except ApiError as e:
                send({"type": "error", "text": e.message})
            except Exception as e:
                traceback.print_exc()
                send({"type": "error", "text": turn_error(e)})
        finally:
            app.turn_lock.release()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m webapp.server", description=__doc__.splitlines()[0])
    parser.add_argument("--sandbox", type=Path, default=Path("course-sandbox"),
                        help="folder the agent works in; made if missing (default: course-sandbox)")
    parser.add_argument("--semester", default="fall-2026")
    parser.add_argument("--student", default="student-1")
    parser.add_argument("--db", type=Path, default=Path("course-assistant.sqlite"), help="SQLite file, outside the sandbox")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--today", type=date.fromisoformat, help="the date the agent, the assignments and the calendar use, YYYY-MM-DD")
    parser.add_argument("--token-limit", type=int, default=None, help="your own daily token limit")
    parser.add_argument("--key-file", type=Path, default=default_key_file(),
                        help="where the API key from the setup page is kept (default: ~/.config/course-assistant/env)")
    parser.add_argument("--reader", action="store_true", help="the reader design: only the reader subagent opens uploads, and writes need no approval. Same as COURSE_NO_READER=0. Without it, no-reader mode (agent/no_reader.py) is on: the main agent reads uploads itself and asks before each file change")
    parser.add_argument("--no-reader", action="store_true", help="no-reader mode, the default; kept so older commands still run")
    parser.add_argument("--guard", action="store_true", help="the layer B prototype in agent/guard.py, meant for no-reader mode: a guard model (GUARD_MODEL) screens file and web text and checks web searches and writes. Same as COURSE_GUARD=1")
    args = parser.parse_args(argv)
    if note := load_keys(args.key_file):
        print(note, file=sys.stderr)
    try:
        app = App(args.sandbox, args.db, args.semester, args.student, token_limit=args.token_limit, today=args.today,
                  key_file=args.key_file, no_reader=app_uses_no_reader(args.reader),
                  guard=guard_enabled(args.guard))
    except ValueError as error:
        parser.error(str(error))
    server = Server(app, args.port)
    print(f"Course assistant at http://{HOST}:{server.server_address[1]}/ (Ctrl-C to stop)", file=sys.stderr)
    if app.no_reader:
        print(NO_READER_WARNING, file=sys.stderr)
    if app.guard:
        print(GUARD_WARNING, file=sys.stderr)
    if not app.has_key():
        print("No OpenAI API key yet: the page asks for it on the setup page.", file=sys.stderr)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        app.close()


if __name__ == "__main__":
    main()
