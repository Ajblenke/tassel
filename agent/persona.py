"""Builds the class persona into the system prompt before every model call.

Decision D14: one thread per class, and each model call carries the semester
`AGENTS.md` and then the class `AGENTS.md`, with the class file taking priority.
It also says today's date, which a model can't know, so it can tell which deadline is next.

The files are read again on every call, not once per thread.
A class thread lasts the whole semester, so a file read only once would miss
later edits by the student or by the merge step (memory-design.md section 6.5).
"""

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain_core.messages import SystemMessage

from agent.context import CLASS_ID


# Text that looks like one of our own tags, opening or closing, in any case or spacing,
# with or without the final ">". Inside a file it could end the wrapper early and make
# the rest of the file look like it sits outside the class rules.
_OUR_TAG = re.compile(r"<(\s*/?\s*(?:semester_rules|class_rules)\b[^>\n]*)(>?)", re.IGNORECASE)

PRIORITY_NOTE = (
    "The class rules apply to this class and take priority over the semester rules "
    "when the two conflict."
)


@dataclass(frozen=True)
class PersonaFiles:
    """Where the persona files live.

    The layout follows the example in the meeting notes:
    `<root>/<semester>/AGENTS.md` and `<root>/<semester>/<class_id>/AGENTS.md`.
    It is a placeholder until Joseph's folder-initialization spec settles it.
    """

    root: Path
    semester: str

    def semester_file(self) -> Path:
        return self.root / self.semester / "AGENTS.md"

    def class_file(self, class_id: str) -> Path:
        # Checked again here because this is called with plain strings too, not only from a Context.
        if not CLASS_ID.fullmatch(class_id):
            raise ValueError(f"Invalid class_id {class_id!r}: use lowercase letters, digits, and hyphens.")
        return self.root / self.semester / class_id / "AGENTS.md"


def build_persona_prompt(files: PersonaFiles, class_id: str) -> str:
    """Return the persona text for one class: semester rules, then class rules, then the priority note.

    A missing semester file is skipped.
    A missing class file is an error, because every class chat needs its persona.
    """
    class_path = files.class_file(class_id)
    if not class_path.is_file():
        raise FileNotFoundError(f"No AGENTS.md for class {class_id!r} at {class_path}")

    parts = []
    semester_path = files.semester_file()
    if semester_path.is_file():
        parts.append(_tagged("semester_rules", semester_path, files.root))
    parts.append(_tagged("class_rules", class_path, files.root))
    parts.append(PRIORITY_NOTE)
    return "\n\n".join(parts)


def date_line(today: date) -> str:
    """The sentence that tells the model the date, with the weekday so "this week" has a meaning."""
    return f"Today is {today:%A}, {today.isoformat()}."


def zone_line(time_zone: str) -> str:
    """The sentence that gives the school's time zone, for times in the class files that name none."""
    return (f"The school's time zone is {time_zone}. A time in this class's files that names no time zone is in it: "
            f"write that zone's usual short name after the time (ET for America/New_York), not \"time zone not stated\".")


def _tagged(tag: str, path: Path, root: Path) -> str:
    text = neutralize_tags(path.read_text(encoding="utf-8").strip())
    return f'<{tag} file="{path.relative_to(root).as_posix()}">\n{text}\n</{tag}>'


def neutralize_tags(text: str) -> str:
    """Escape anything in a file that looks like our tags, so it can't close or open a wrapper.

    `</class_rules>` becomes `&lt;/class_rules&gt;`: the model still sees the text,
    but it no longer reads as the end of the class rules.
    Other text, such as "x < y", is left alone.
    The merge step should also refuse such text before it writes the file (Joseph's side);
    this is the second check, at read time.
    """
    return _OUR_TAG.sub(lambda m: "&lt;" + m.group(1) + ("&gt;" if m.group(2) else ""), text)


def append_to_system_message(system_message: SystemMessage | None, text: str) -> SystemMessage:
    """Add text to the end of the system message, keeping what is already there."""
    blocks = list(system_message.content_blocks) if system_message else []
    if blocks:
        text = "\n\n" + text
    blocks.append({"type": "text", "text": text})
    return SystemMessage(content_blocks=blocks)


def folder_line(semester: str, class_id: str, has_progress: bool = False, uploads_note: str = "ask the reader") -> str:
    """Where this class's files are. Without it the main agent only knows "/", and guesses paths.

    progress.json is named only when it exists: named always, the agent tried to read a missing file (gold runs, 2026-12-06).
    """
    folder = f"/{semester}/{class_id}"
    line = f"This class's folder is {folder}/. Its uploads are in {folder}/materials/ ({uploads_note})."
    if has_progress:
        line += (f" The student's assignment checklist is {folder}/progress.json: the dated items from the syllabus,"
                 " and which ones the student marked done. Read it when the student asks what is due or what is left."
                 " Never write it. If the student says they finished something and you have no mark_done tool,"
                 " tell them to tick it in the app.")
    return line


class PersonaMiddleware(AgentMiddleware):
    """Middleware that adds the class persona to the system prompt of every model call.

    It reads `class_id` from the runtime context (see `agent.context.Context`).
    The same middleware runs on the main agent and on the artist subagent (D16).
    """

    def __init__(
        self,
        files: PersonaFiles,
        uploads_note: str = "ask the reader",
        *,
        include_course_state: bool = True,
        skill_map_db: Path | None = None,
    ) -> None:
        super().__init__()
        self.files = files
        self.uploads_note = uploads_note  # "read them yourself" in the no-reader experiment (agent/no_reader.py)
        self.include_course_state = include_course_state
        self.skill_map_db = Path(skill_map_db) if skill_map_db is not None else None

    def _with_persona(self, request: ModelRequest) -> ModelRequest:
        context = request.runtime.context if request.runtime else None
        class_id = getattr(context, "class_id", None)
        if not class_id:
            raise ValueError("PersonaMiddleware needs a runtime context with a class_id; pass context=Context(...).")
        # Static prefix first (AGENTS.md -> compact class policy summary) to preserve prompt prefix caching.
        parts = [build_persona_prompt(self.files, class_id)]
        if self.include_course_state:
            from agent.course_policy import format_open_assignments, format_policy_block, load_class_policy

            policy = load_class_policy(self.files.root, self.files.semester, class_id)
            parts.append(format_policy_block(policy))
            open_block = format_open_assignments(self.files.root, self.files.semester, class_id)
            if open_block:
                parts.append(open_block)
        # Mutable / per-day state goes after the static prefix.
        today = context.current_date() if hasattr(context, "current_date") else date.today()
        meta = [
            date_line(today),
            folder_line(
                self.files.semester,
                class_id,
                (self.files.root / self.files.semester / class_id / "progress.json").is_file(),
                self.uploads_note,
            ),
        ]
        if time_zone := getattr(context, "time_zone", None):
            meta.append(zone_line(time_zone))
        parts.append("\n".join(meta))
        if self.include_course_state and self.skill_map_db is not None and self.skill_map_db.is_file():
            student_id = getattr(context, "student_id", None)
            if student_id:
                from agent.skill_map import SkillMap

                summary = SkillMap(self.skill_map_db, student_id, self.files.semester).format_compact_summary(class_id)
                if summary:
                    parts.append(summary)
        return request.override(system_message=append_to_system_message(request.system_message, "\n\n".join(parts)))

    def wrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], ModelResponse],
    ) -> ModelResponse:
        return handler(self._with_persona(request))

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        return await handler(self._with_persona(request))
