"""The student's answers to the tool gate's approval requests, saved in the SQLite file (D43).

Every "ask" from the tool gate gets one row: which agent wanted which tool on which file, and the answer.
`how` says where the answer came from:

- `student`: the student answered this request (approve, or reject with an optional message).
- `accept_all`: the student had chosen "accept all" earlier in the same chat session ("Approval batches" rule).
- `no_answer`: no answer in time, or the page closed; it counts as a reject.

The content of a write is not stored, only its path: the file itself is in the sandbox if it was approved.
For `mark_done` and `mark_not_done`, which change no file, the `path` column holds the assignment
as the agent named it, such as "HW4".
"""

import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS approvals (
  id INTEGER PRIMARY KEY,
  student_id TEXT NOT NULL,
  semester TEXT NOT NULL,
  class_id TEXT NOT NULL,
  tool TEXT NOT NULL,
  path TEXT NOT NULL,
  description TEXT NOT NULL,
  answer TEXT NOT NULL CHECK (answer IN ('approve', 'reject')),
  how TEXT NOT NULL CHECK (how IN ('student', 'accept_all', 'no_answer')),
  message TEXT NOT NULL,
  at TEXT NOT NULL
)
"""


def _connect(db: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db), timeout=30)
    conn.execute(SCHEMA)
    return conn


def request_path(request: dict) -> str:
    """The file a request is about, or the assignment for mark_done and mark_not_done; empty if it names neither."""
    args = request.get("args") if isinstance(request.get("args"), dict) else {}
    return str(args.get("file_path") or args.get("path") or args.get("assignment") or "")


def record_approval(db: Path, request: dict, answer: dict, *, how: str, student_id: str, semester: str,
                    class_id: str, at: datetime | None = None) -> None:
    """Save one approval request from the tool gate and the answer it got."""
    stamp = (at or datetime.now()).isoformat(timespec="seconds")
    kind = "approve" if answer.get("type") == "approve" else "reject"
    with closing(_connect(db)) as conn, conn:
        conn.execute(
            "INSERT INTO approvals (student_id, semester, class_id, tool, path, description, answer, how, message, at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (student_id, semester, class_id, str(request.get("name") or ""), request_path(request),
             str(request.get("description") or ""), kind, how, str(answer.get("message") or ""), stamp),
        )


def approvals_for(db: Path, student_id: str, semester: str, class_id: str | None = None) -> list[dict]:
    """A student's saved approvals, oldest first; one class only when class_id is given."""
    query = "SELECT * FROM approvals WHERE student_id = ? AND semester = ?"
    params: list = [student_id, semester]
    if class_id is not None:
        query += " AND class_id = ?"
        params.append(class_id)
    with closing(_connect(db)) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(row) for row in conn.execute(query + " ORDER BY id", params)]
