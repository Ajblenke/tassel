"""Per-class mastery skill map, stored in the app's SQLite file outside the sandbox.

Tracks fine-grained topic subskills on a 0-5 mastery scale with strict earned-vs-told invariants:
- `status == "told"` is always capped at level 3 (being told an answer never grants mastery).
- Raising a subskill to level 4 or 5 with `status == "earned"` requires at least 2 passed independent checks.

Only the main agent gets `get_skill_map` and `update_skill_map` (the policy table denies them to all subagents),
and student/class identity always comes from the runtime context, never from tool arguments.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Any

from langchain.tools import ToolRuntime, tool
from langchain_core.tools import BaseTool

from agent.persona import neutralize_tags

TOOL_NAMES = ("get_skill_map", "update_skill_map")

LEVEL_LABELS: dict[int, str] = {
    0: "unaware",
    1: "heard of it",
    2: "can follow along",
    3: "can do with help",
    4: "can do independently",
    5: "can teach it / handle edge cases",
}
VALID_STATUSES: tuple[str, ...] = ("unassessed", "told", "earned")
MIN_MASTERED_CHECKS = 2

SCHEMA = """
CREATE TABLE IF NOT EXISTS skill_map (
  id INTEGER PRIMARY KEY,
  student_id TEXT NOT NULL,
  semester TEXT NOT NULL,
  class_id TEXT NOT NULL,
  topic TEXT NOT NULL,
  subskill TEXT NOT NULL,
  level INTEGER NOT NULL,
  status TEXT NOT NULL,
  misconceptions TEXT NOT NULL,
  checks_passed INTEGER NOT NULL DEFAULT 0,
  last_reviewed_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(student_id, semester, class_id, topic, subskill)
)
"""


def _connect(db: Path) -> sqlite3.Connection:
    path = Path(db)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=30)
    conn.execute(SCHEMA)
    return conn


def _decode_misconceptions(raw: str) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [str(x).strip() for x in parsed if str(x).strip()]
    except ValueError:
        pass
    cleaned = raw.strip()
    return [cleaned] if cleaned else []


def _merge_misconceptions(existing: list[str], misconception: str) -> list[str]:
    out = [m for m in existing if m]
    cleaned = str(misconception or "").strip()
    if cleaned and cleaned not in out:
        out.append(cleaned)
    return out


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    item = dict(row)
    item["misconceptions"] = _decode_misconceptions(str(item.get("misconceptions") or ""))
    return item


class SkillMap:
    """SQLite-backed mastery skill map for one student in one semester."""

    def __init__(self, db: Path, student_id: str, semester: str) -> None:
        self.db = Path(db)
        self.student_id = student_id
        self.semester = semester

    def get_subskills(self, class_id: str, topic: str | None = None) -> list[dict[str, Any]]:
        """Recorded subskills for one class, optionally filtered by topic (case-insensitive)."""
        query = "SELECT * FROM skill_map WHERE student_id = ? AND semester = ? AND class_id = ?"
        params: list[Any] = [self.student_id, self.semester, class_id]
        if topic is not None and topic.strip():
            query += " AND LOWER(topic) = LOWER(?)"
            params.append(topic.strip())
        with closing(_connect(self.db)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(query + " ORDER BY topic, id", params).fetchall()
        return [_row_to_dict(row) for row in rows]

    def upsert_subskill(
        self,
        class_id: str,
        topic: str,
        subskill: str,
        *,
        level: int,
        status: str,
        misconception: str = "",
        passed_check: bool = False,
        at: datetime | None = None,
    ) -> dict[str, Any]:
        """Insert or update one subskill while enforcing earned-vs-told mastery invariants."""
        topic_clean = str(topic or "").strip()
        subskill_clean = str(subskill or "").strip()
        if not topic_clean:
            raise ValueError("topic must be non-empty")
        if not subskill_clean:
            raise ValueError("subskill must be non-empty")
        if isinstance(level, bool) or not isinstance(level, int) or level not in LEVEL_LABELS:
            raise ValueError(f"level must be an integer from 0 to 5, got {level!r}")
        status_clean = str(status or "").strip().lower()
        if status_clean not in VALID_STATUSES:
            raise ValueError(f"status must be one of {VALID_STATUSES}, got {status!r}")

        stamp = (at or datetime.now()).isoformat(timespec="seconds")
        with closing(_connect(self.db)) as conn, conn:
            conn.row_factory = sqlite3.Row
            existing = conn.execute(
                "SELECT * FROM skill_map WHERE student_id = ? AND semester = ? AND class_id = ?"
                " AND topic = ? AND subskill = ?",
                (self.student_id, self.semester, class_id, topic_clean, subskill_clean),
            ).fetchone()

            prior_checks = int(existing["checks_passed"]) if existing is not None else 0
            prior_misconceptions = _decode_misconceptions(str(existing["misconceptions"])) if existing is not None else []
            misconceptions = _merge_misconceptions(prior_misconceptions, misconception)

            stored_level = level
            note = ""
            if status_clean == "told":
                checks_passed = 0
                if stored_level > 3:
                    stored_level = 3
                    note = (
                        "Capped at level 3 because status is 'told'; independent recall is required "
                        "before earning level 4/5."
                    )
            elif status_clean == "earned":
                checks_passed = prior_checks + (1 if passed_check else 0)
                if stored_level >= 4 and checks_passed < MIN_MASTERED_CHECKS:
                    stored_level = 3
                    needed = MIN_MASTERED_CHECKS - checks_passed
                    plural = "one more independent check is" if needed == 1 else f"{needed} more independent checks are"
                    note = f"Capped at level 3: {plural} needed to earn level 4/5."
            else:
                checks_passed = prior_checks
                if stored_level > 3:
                    stored_level = 3
                    note = "Capped at level 3 because status is 'unassessed'; earn level 4/5 via independent checks."

            misconceptions_json = json.dumps(misconceptions, ensure_ascii=False)
            conn.execute(
                """
                INSERT INTO skill_map (
                  student_id, semester, class_id, topic, subskill,
                  level, status, misconceptions, checks_passed, last_reviewed_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(student_id, semester, class_id, topic, subskill) DO UPDATE SET
                  level = excluded.level,
                  status = excluded.status,
                  misconceptions = excluded.misconceptions,
                  checks_passed = excluded.checks_passed,
                  last_reviewed_at = excluded.last_reviewed_at,
                  updated_at = excluded.updated_at
                """,
                (
                    self.student_id,
                    self.semester,
                    class_id,
                    topic_clean,
                    subskill_clean,
                    stored_level,
                    status_clean,
                    misconceptions_json,
                    checks_passed,
                    stamp,
                    stamp,
                ),
            )
            saved = conn.execute(
                "SELECT * FROM skill_map WHERE student_id = ? AND semester = ? AND class_id = ?"
                " AND topic = ? AND subskill = ?",
                (self.student_id, self.semester, class_id, topic_clean, subskill_clean),
            ).fetchone()

        result = _row_to_dict(saved)
        result["capped"] = stored_level != level
        result["note"] = note
        return result

    def weak_subskills(self, class_id: str, topic: str | None = None, max_level: int = 2) -> list[dict[str, Any]]:
        """Subskills with `level <= max_level` or `status == 'told'`, sorted weakest/told-first."""
        rows = self.get_subskills(class_id, topic=topic)
        weak = [r for r in rows if r["level"] <= max_level or r["status"] == "told"]
        weak.sort(key=lambda r: (r["level"], 0 if r["status"] == "told" else 1, r["topic"].lower(), r["subskill"].lower()))
        return weak

    def mastered_subskills(self, class_id: str, topic: str | None = None, min_level: int = 4) -> list[dict[str, Any]]:
        """Subskills with `level >= min_level` and `status == 'earned'`."""
        rows = self.get_subskills(class_id, topic=topic)
        mastered = [r for r in rows if r["level"] >= min_level and r["status"] == "earned"]
        mastered.sort(key=lambda r: (-r["level"], r["topic"].lower(), r["subskill"].lower()))
        return mastered

    def render_ascii(self, class_id: str, topic: str | None = None) -> str:
        """Render a readable ASCII/Unicode progress map with mastery bars and status markers."""
        rows = self.get_subskills(class_id, topic=topic)
        if not rows:
            scope = f" for topic '{topic}'" if topic and topic.strip() else ""
            return f"No skill map entries recorded for {class_id}{scope} yet."

        total_points = sum(r["level"] for r in rows)
        max_points = len(rows) * 5
        overall_pct = round(100 * total_points / max_points) if max_points else 0
        header_scope = f" ({topic.strip()})" if topic and topic.strip() else ""
        lines = [f"Skill Map: {class_id}{header_scope} — Overall: {overall_pct}% ({total_points}/{max_points})"]

        width = min(max(len(r["subskill"]) for r in rows), 36)
        grouped: dict[str, list[dict[str, Any]]] = {}
        for row in rows:
            grouped.setdefault(row["topic"], []).append(row)

        for topic_name, items in grouped.items():
            lines.append(f"\n[{topic_name}]")
            for item in items:
                level = int(item["level"])
                status = item["status"]
                bar = "\u2588" * level + "\u2591" * (5 - level)
                if status == "told":
                    marker = "[told - review]"
                elif level >= 4 and status == "earned":
                    marker = "* independent"
                elif level <= 2:
                    marker = "<- gap"
                else:
                    marker = f"({LEVEL_LABELS[level]})"
                lines.append(f"  {item['subskill']:<{width}}  {bar} {level}/5  {marker}")
                if item["misconceptions"]:
                    lines.append(f"    misconceptions: {'; '.join(item['misconceptions'])}")

        mastered_count = len(self.mastered_subskills(class_id, topic=topic))
        weak_count = len(self.weak_subskills(class_id, topic=topic))
        lines.append(f"\nSummary: {mastered_count} mastered, {weak_count} gaps/told to review, {len(rows)} total subskills.")
        return "\n".join(lines)

    def format_compact_summary(self, class_id: str) -> str:
        """Compact mutable tail summary for `PersonaMiddleware`, or `""` when no subskills exist."""
        rows = self.get_subskills(class_id)
        if not rows:
            return ""
        total_points = sum(r["level"] for r in rows)
        overall_pct = round(100 * total_points / (len(rows) * 5))
        weak = self.weak_subskills(class_id)
        mastered = self.mastered_subskills(class_id)
        lines = [
            f"Skill map summary ({len(rows)} subskills, {overall_pct}% overall; "
            f"{len(mastered)} mastered, {len(weak)} gaps/told):"
        ]
        if weak:
            weak_items = []
            for item in weak[:6]:
                tag = " [told]" if item["status"] == "told" else ""
                weak_items.append(
                    f"{neutralize_tags(item['topic'])} / {neutralize_tags(item['subskill'])} ({item['level']}/5{tag})"
                )
            extra = f" (+{len(weak) - 6} more)" if len(weak) > 6 else ""
            lines.append("- Priority gaps/review: " + ", ".join(weak_items) + extra)
        if mastered:
            mastered_items = [
                f"{neutralize_tags(item['topic'])} / {neutralize_tags(item['subskill'])} ({item['level']}/5)"
                for item in mastered[:6]
            ]
            extra = f" (+{len(mastered) - 6} more)" if len(mastered) > 6 else ""
            lines.append("- Mastered (independent): " + ", ".join(mastered_items) + extra)
        lines.append("Use get_skill_map for the full map or update_skill_map after diagnostic and review checks.")
        return "\n".join(lines)


def make_skill_map_tools(db: Path, semester: str) -> list[BaseTool]:
    """Narrow main-agent tools `get_skill_map` and `update_skill_map` backed by SQLite outside the sandbox."""
    db_path = Path(db)

    @tool
    def get_skill_map(runtime: ToolRuntime, topic: str = "") -> str:
        """Show the student's current mastery skill map for this class, optionally filtered to one topic."""
        context = runtime.context
        skill_map = SkillMap(db_path, context.student_id, semester)
        return skill_map.render_ascii(context.class_id, topic=topic or None)

    @tool
    def update_skill_map(
        topic: str,
        subskill: str,
        level: int,
        status: str,
        runtime: ToolRuntime,
        misconception: str = "",
        passed_check: bool = False,
    ) -> str:
        """Record or update one subskill in this class's mastery skill map.

        `level` is an integer 0-5 (0 unaware, 1 heard of it, 2 can follow along, 3 can do with help,
        4 can do independently, 5 can teach it / handle edge cases).
        `status` is "unassessed", "told", or "earned".
        Set `passed_check=True` only when the student answered an independent check without being told.
        """
        context = runtime.context
        skill_map = SkillMap(db_path, context.student_id, semester)
        try:
            saved = skill_map.upsert_subskill(
                context.class_id,
                topic,
                subskill,
                level=level,
                status=status,
                misconception=misconception,
                passed_check=passed_check,
            )
        except ValueError as error:
            return f"Error: could not update skill map ({error})."
        msg = (
            f"Updated skill map: {saved['topic']} / {saved['subskill']} -> "
            f"level {saved['level']}/5 ({saved['status']}, checks_passed={saved['checks_passed']})."
        )
        if saved["note"]:
            msg += f" {saved['note']}"
        return msg

    for t in (get_skill_map, update_skill_map):
        t.metadata = {**(t.metadata or {}), "skill_map_db": str(db_path)}

    return [get_skill_map, update_skill_map]
