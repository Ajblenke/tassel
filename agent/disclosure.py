"""Per-assignment AI disclosure log, stored in the app's SQLite file outside the sandbox.

Records how the student used the assistant on an assignment and formats a ready-to-paste disclosure note
matching the class's syllabus AI policy.

Only the main agent gets `log_ai_use` and `get_disclosure_note` (the policy table denies them to all subagents),
and student/class identity always comes from the runtime context, never from tool arguments.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Any

from langchain.tools import ToolRuntime, tool
from langchain_core.tools import BaseTool

TOOL_NAMES = ("log_ai_use", "get_disclosure_note")

SCHEMA = """
CREATE TABLE IF NOT EXISTS disclosures (
  id INTEGER PRIMARY KEY,
  student_id TEXT NOT NULL,
  semester TEXT NOT NULL,
  class_id TEXT NOT NULL,
  assignment TEXT NOT NULL,
  mode TEXT NOT NULL,
  summary TEXT NOT NULL,
  files_used TEXT NOT NULL,
  created_at TEXT NOT NULL
)
"""


def _connect(db: Path) -> sqlite3.Connection:
    path = Path(db)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=30)
    conn.execute(SCHEMA)
    return conn


def _normalize_files(files_used: Sequence[str] | str | None) -> list[str]:
    if not files_used:
        return []
    if isinstance(files_used, str):
        items = [files_used]
    else:
        items = list(files_used)
    out: list[str] = []
    for item in items:
        cleaned = str(item).strip()
        if cleaned and cleaned not in out:
            out.append(cleaned)
    return out


def _decode_files(raw: str) -> list[str]:
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [str(x) for x in parsed if str(x).strip()]
    except ValueError:
        pass
    return [raw] if raw else []


def log_disclosure(
    db: Path,
    *,
    student_id: str,
    semester: str,
    class_id: str,
    assignment: str,
    mode: str,
    summary: str,
    files_used: Sequence[str] | str | None = (),
    at: datetime | None = None,
) -> int:
    """Save one AI-use entry for an assignment and return its row id."""
    assignment_clean = str(assignment or "").strip()
    mode_clean = str(mode or "").strip()
    summary_clean = str(summary or "").strip()
    if not assignment_clean:
        raise ValueError("assignment must be non-empty")
    if not mode_clean:
        raise ValueError("mode must be non-empty")
    if not summary_clean:
        raise ValueError("summary must be non-empty")
    files_json = json.dumps(_normalize_files(files_used), ensure_ascii=False)
    stamp = (at or datetime.now()).isoformat(timespec="seconds")
    with closing(_connect(db)) as conn, conn:
        cur = conn.execute(
            "INSERT INTO disclosures (student_id, semester, class_id, assignment, mode, summary, files_used, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (student_id, semester, class_id, assignment_clean, mode_clean, summary_clean, files_json, stamp),
        )
        return int(cur.lastrowid)


def list_disclosures(
    db: Path,
    student_id: str,
    semester: str,
    class_id: str | None = None,
    *,
    assignment: str | None = None,
) -> list[dict[str, Any]]:
    """Logged AI-use entries, oldest first, filtered by student, semester, and optionally class and assignment."""
    query = "SELECT * FROM disclosures WHERE student_id = ? AND semester = ?"
    params: list[Any] = [student_id, semester]
    if class_id is not None:
        query += " AND class_id = ?"
        params.append(class_id)
    if assignment is not None and assignment.strip():
        query += " AND LOWER(assignment) = LOWER(?)"
        params.append(assignment.strip())
    with closing(_connect(db)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(query + " ORDER BY id", params).fetchall()
    out: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        item["files_used"] = _decode_files(str(item.get("files_used") or ""))
        out.append(item)
    return out


def format_disclosure_note(
    entries: Sequence[dict[str, Any]],
    *,
    assignment: str | None = None,
    course: str = "",
    disclosure_format: str = "",
) -> str:
    """Format logged AI-use entries into a clear, paste-ready disclosure note for submission."""
    if not entries:
        target = f" for {assignment}" if assignment else ""
        return f"No AI use has been logged{target} yet."
    label_parts = [p for p in (course.strip(), (assignment or "").strip()) if p]
    heading = f"AI Disclosure Note ({' - '.join(label_parts)}):" if label_parts else "AI Disclosure Note:"
    lines = [heading]
    for entry in entries:
        date_part = str(entry.get("created_at") or "")[:10]
        entry_assignment = str(entry.get("assignment") or "").strip()
        mode = str(entry.get("mode") or "").strip()
        summary = str(entry.get("summary") or "").strip()
        files = entry.get("files_used") or []
        if isinstance(files, str):
            files = _decode_files(files)
        prefix = f"[{date_part}] " if date_part else ""
        title = f"{entry_assignment} ({mode})" if not assignment and entry_assignment else mode
        line = f"- {prefix}{title}: {summary}"
        if files:
            line += f" [files: {', '.join(files)}]"
        lines.append(line)
    if disclosure_format.strip():
        lines.append(f"Syllabus requirement: {disclosure_format.strip()}")
    return "\n".join(lines)


def make_disclosure_tools(db: Path, semester: str, *, sandbox: Path | None = None) -> list[BaseTool]:
    """Narrow main-agent tools `log_ai_use` and `get_disclosure_note` backed by SQLite outside the sandbox."""

    @tool
    def log_ai_use(
        assignment: str,
        mode: str,
        summary: str,
        runtime: ToolRuntime,
        files_used: list[str] | None = None,
    ) -> str:
        """Record one permitted AI-assisted interaction on an assignment for the student's disclosure note.

        `assignment` is the assignment name (such as "HW5" or "PS7").
        `mode` describes the kind of help (such as "debugging", "concept_explanation", "homework_code", or "worked_solution").
        `summary` is a short one-line description of what the assistant helped with.
        `files_used` is an optional list of course files referenced.
        """
        context = runtime.context
        try:
            row_id = log_disclosure(
                db,
                student_id=context.student_id,
                semester=semester,
                class_id=context.class_id,
                assignment=assignment,
                mode=mode,
                summary=summary,
                files_used=files_used or (),
            )
        except ValueError as error:
            return f"Error: could not log AI use ({error})."
        return f"Logged AI use #{row_id} for {assignment} ({mode})."

    @tool
    def get_disclosure_note(runtime: ToolRuntime, assignment: str | None = None) -> str:
        """Format a paste-ready AI disclosure note from the AI-use entries logged for this class (or one assignment)."""
        context = runtime.context
        entries = list_disclosures(
            db,
            context.student_id,
            semester,
            context.class_id,
            assignment=assignment,
        )
        course = ""
        disclosure_format = ""
        if sandbox is not None:
            from agent.course_policy import load_class_policy

            policy = load_class_policy(sandbox, semester, context.class_id)
            course = policy.course
            disclosure_format = policy.disclosure_format
        return format_disclosure_note(
            entries,
            assignment=assignment,
            course=course,
            disclosure_format=disclosure_format,
        )

    return [log_ai_use, get_disclosure_note]
