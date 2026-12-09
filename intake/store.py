"""Saves an accepted upload: the record in SQLite, the Markdown in materials/, the original outside the sandbox."""

import datetime as dt
import json
import os
import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from agent.context import CLASS_ID, Context
from agent.storage import check_db_path
from intake.authority import SOURCES, STRONGEST_FIRST, can_lower, can_replace
from intake.extract import Document, IntakeError
from intake.lint import Finding, lint
from intake.match import normalize_name, similarity, verdict

# The code-made list of a class's active uploads and their sources, in the class folder (issue #24).
# The agents read it to rank files that disagree; the policy table denies every agent write to it.
SOURCES_FILE = "sources.json"

# Names that some agent harnesses load as instructions.
INSTRUCTION_NAMES = {"agents", "claude", "gemini", "skill", "copilot-instructions"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS uploads (
  id INTEGER PRIMARY KEY,
  student_id TEXT NOT NULL,
  semester TEXT NOT NULL,
  class_id TEXT NOT NULL,
  name TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  path TEXT NOT NULL,
  source TEXT NOT NULL,
  level INTEGER NOT NULL,
  text TEXT NOT NULL,
  findings TEXT NOT NULL,
  added_at TEXT NOT NULL,
  superseded_by INTEGER REFERENCES uploads(id),
  removed_at TEXT
);
"""

# An active upload is neither replaced nor removed. The index has a new name, because the old one
# (uploads_active) did not exclude removed rows, so a removed file could not be added again.
ACTIVE = "superseded_by IS NULL AND removed_at IS NULL"
INDEX = f"""
DROP INDEX IF EXISTS uploads_active;
CREATE UNIQUE INDEX IF NOT EXISTS uploads_live
  ON uploads (student_id, semester, class_id, sha256) WHERE {ACTIVE};
"""


def migrate(con: sqlite3.Connection) -> None:
    """Bring a SQLite file made before removed_at up to date. Safe to run on every connection."""
    if "removed_at" not in {r[1] for r in con.execute("PRAGMA table_info(uploads)")}:
        try:
            con.execute("ALTER TABLE uploads ADD COLUMN removed_at TEXT")
        except sqlite3.OperationalError as e:  # another connection added it first
            if "duplicate column" not in str(e):
                raise
    con.executescript(INDEX)


@dataclass(frozen=True)
class Match:
    id: int
    name: str
    source: str
    score: float
    verdict: str


class Library:
    def __init__(self, sandbox: Path, db: Path, student_id: str, semester: str, *, guard: Any = None) -> None:
        """With `guard` (an `agent.guard.Guard`, the guard screen prototype), `save` screens each upload once
        with the guard model and keeps the verdict in the `guard_screens` table."""
        if not CLASS_ID.fullmatch(semester):
            raise IntakeError("The semester must be like fall-2026.")
        self.sandbox, self.db = sandbox.resolve(), check_db_path(db, sandbox)
        self.student_id, self.semester = student_id, semester
        self.originals = check_db_path(self.db.parent / "originals", sandbox)
        self.guard = guard

    def _connect(self) -> sqlite3.Connection:
        self.db.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(self.db, timeout=10, isolation_level=None)
        con.row_factory = sqlite3.Row
        con.executescript(SCHEMA)
        migrate(con)
        return con

    def _class_dir(self, class_id: str) -> Path:
        Context(self.student_id, class_id)  # checks both IDs
        folder = self.sandbox / self.semester / class_id
        if not folder.is_dir():
            raise IntakeError(f"There is no class folder for {class_id}.")
        if folder.resolve() != folder:
            raise IntakeError("The class folder is a symbolic link.")
        return folder

    def classes(self) -> list[str]:
        folder = self.sandbox / self.semester
        return sorted(p.name for p in folder.iterdir() if p.is_dir() and CLASS_ID.fullmatch(p.name)) if folder.is_dir() else []

    def active(self, class_id: str | None = None) -> list[sqlite3.Row]:
        with closing(self._connect()) as con:
            return con.execute(
                f"SELECT * FROM uploads WHERE student_id=? AND semester=? AND {ACTIVE}"
                " AND (? IS NULL OR class_id=?) ORDER BY id",
                (self.student_id, self.semester, class_id, class_id),
            ).fetchall()

    def duplicate(self, doc: Document, class_id: str) -> str | None:
        return next((r["name"] for r in self.active(class_id) if r["sha256"] == doc.sha256), None)

    def matches(self, doc: Document, class_id: str) -> list[Match]:
        found = []
        for row in self.active(class_id):
            score = similarity(doc.text, row["text"])
            kind = verdict(normalize_name(doc.name) == normalize_name(row["name"]), score)
            if kind != "new":
                found.append(Match(row["id"], row["name"], row["source"], score, kind))
        return sorted(found, key=lambda m: -m.score)

    def save(self, doc: Document, class_id: str, source: str, *, replaces: int | None = None) -> Path:
        """Store the upload. The caller has asked the student about the findings and the match."""
        if source not in SOURCES:
            raise IntakeError(f"The source must be one of: {', '.join(SOURCES)}.")
        findings: list[Finding] = lint(doc)
        if any(f.level == "stop" for f in findings):
            raise IntakeError("A check stopped this file.")
        folder = self._class_dir(class_id) / "materials"
        if folder.is_symlink():
            raise IntakeError("The materials folder is a symbolic link.")
        folder.mkdir(exist_ok=True)
        created: list[Path] = []
        with closing(self._connect()) as con:
            con.execute("BEGIN IMMEDIATE")
            try:
                key = (self.student_id, self.semester, class_id)
                where = f"student_id=? AND semester=? AND class_id=? AND {ACTIVE}"
                if con.execute(f"SELECT 1 FROM uploads WHERE {where} AND sha256=?", (*key, doc.sha256)).fetchone():
                    raise IntakeError("This exact file is already added.")
                old = None
                if replaces is not None:
                    old = con.execute(f"SELECT * FROM uploads WHERE {where} AND id=?", (*key, replaces)).fetchone()
                    if old is None:
                        raise IntakeError("The upload to replace is not in this class.")
                    if not can_replace(source, old["source"]):
                        raise IntakeError(f"A file from source {source} can't replace {old['name']} (source: {old['source']}).")
                target = self._free_path(folder, doc.name)
                self.originals.mkdir(parents=True, exist_ok=True)
                original = self.originals / f"{doc.sha256}{doc.suffix}"
                if not original.exists():
                    self._write_new(original, doc.data, created)
                self._write_new(target, doc.markdown.encode("utf-8", "replace"), created)
                new_id = con.execute(
                    "INSERT INTO uploads (student_id, semester, class_id, name, sha256, path, source, level, text, findings, added_at)"
                    " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (*key, doc.name, doc.sha256, target.relative_to(self.sandbox).as_posix(), source, SOURCES[source],
                     doc.text.encode("utf-8", "replace").decode(), ",".join(sorted({f.code for f in findings})),
                     dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")),
                ).lastrowid
                if old is not None:
                    con.execute("UPDATE uploads SET superseded_by=? WHERE id=?", (new_id, old["id"]))
                con.execute("COMMIT")
            except BaseException:
                if con.in_transaction:
                    con.execute("ROLLBACK")
                for path in created:
                    path.unlink(missing_ok=True)
                raise
        if old is not None:
            # After the commit, so a failure can't lose the old text; the record and original keep it.
            (self.sandbox / old["path"]).unlink(missing_ok=True)
        self.write_sources(class_id)
        if self.guard is not None:
            from agent.guard import screen_and_store

            # After the commit: a slow or failed guard call never loses the upload. An error is stored,
            # and each read of the file is then screened again (fail closed).
            screen_and_store(self.guard, self.db, target, upload_id=new_id, name=doc.name)
        return target

    def lower_source(self, upload_id: int, source: str) -> sqlite3.Row:
        """Give an active upload of this student a weaker source. Raising one is refused: only code sets a stronger level."""
        if source not in SOURCES:
            raise IntakeError(f"The source must be one of: {', '.join(SOURCES)}.")
        with closing(self._connect()) as con:
            con.execute("BEGIN IMMEDIATE")
            try:
                where = f"student_id=? AND semester=? AND {ACTIVE} AND id=?"
                row = con.execute(f"SELECT * FROM uploads WHERE {where}", (self.student_id, self.semester, upload_id)).fetchone()
                if row is None:
                    raise IntakeError("There is no such upload.")
                if not can_lower(source, row["source"]):
                    raise IntakeError(f"{row['name']} can't change from source {row['source']} to {source}: only a weaker source is allowed.")
                con.execute("UPDATE uploads SET source=?, level=? WHERE id=?", (source, SOURCES[source], upload_id))
                row = con.execute("SELECT * FROM uploads WHERE id=?", (upload_id,)).fetchone()
                con.execute("COMMIT")
            except BaseException:
                if con.in_transaction:
                    con.execute("ROLLBACK")
                raise
        self.write_sources(row["class_id"])
        return row

    def remove(self, upload_id: int) -> sqlite3.Row:
        """Take an active upload of this student out of the class: its Markdown leaves materials/, so no agent reads it.
        The record and the original in originals/ stay as evidence, as for a replaced upload.
        The same file can then be added again."""
        with closing(self._connect()) as con:
            con.execute("BEGIN IMMEDIATE")
            try:
                where = f"student_id=? AND semester=? AND {ACTIVE} AND id=?"
                row = con.execute(f"SELECT * FROM uploads WHERE {where}", (self.student_id, self.semester, upload_id)).fetchone()
                if row is None:
                    raise IntakeError("There is no such upload.")
                con.execute("UPDATE uploads SET removed_at=? WHERE id=?",
                            (dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), upload_id))
                row = con.execute("SELECT * FROM uploads WHERE id=?", (upload_id,)).fetchone()
                con.execute("COMMIT")
            except BaseException:
                if con.in_transaction:
                    con.execute("ROLLBACK")
                raise
        # After the commit, as in save(): a failure leaves the file in place, never a live record with no file.
        (self.sandbox / row["path"]).unlink(missing_ok=True)
        self.write_sources(row["class_id"])
        return row

    def write_sources(self, class_id: str) -> Path:
        """Rewrite the class's sources.json from the records: each active upload's path and source, strongest first.

        Call it after every change to a class's uploads (save, replace, lower, remove), so the agents never rank
        files from an old list. Only code writes it: paths are made by `_free_path`, and no upload text goes in.
        """
        rows = sorted(self.active(class_id), key=lambda r: (STRONGEST_FIRST.index(r["source"]), r["path"]))
        entries = [{"path": "/" + r["path"], "source": r["source"]} for r in rows]
        target = self._class_dir(class_id) / SOURCES_FILE
        if target.is_symlink():
            raise IntakeError(f"{SOURCES_FILE} is a symbolic link.")
        temp = target.with_name(f".{SOURCES_FILE}.tmp")
        temp.unlink(missing_ok=True)
        self._write_new(temp, (json.dumps(entries, indent=2) + "\n").encode(), [])
        os.replace(temp, target)
        return target

    @staticmethod
    def _write_new(path: Path, data: bytes, created: list[Path]) -> None:
        with open(path, "xb") as file:  # never overwrites, and refuses an existing symlink
            created.append(path)
            file.write(data)
            file.flush()
            os.fsync(file.fileno())

    @staticmethod
    def _free_path(folder: Path, name: str) -> Path:
        stem = re.sub(r"[^a-z0-9]+", "-", Path(name).stem.lower()).strip("-")[:60] or "upload"
        if stem in INSTRUCTION_NAMES:
            stem = f"upload-{stem}"
        taken = {p.name.lower() for p in folder.iterdir()}
        candidate, n = f"{stem}.md", 2
        while candidate in taken:
            candidate, n = f"{stem}-{n}.md", n + 1
        return folder / candidate
