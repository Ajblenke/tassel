"""Builds the class persona into the system prompt before every model call.

Decision D14: one thread per class, and each model call carries the semester
`AGENTS.md` and then the class `AGENTS.md`, with the class file taking priority.

The files are read again on every call, not once per thread.
A class thread lasts the whole semester, so a file read only once would miss
later edits by the student or by the merge step (memory-design.md section 6.5).
"""

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain_core.messages import SystemMessage

# Class IDs become folder names, so only allow simple slugs such as
# "designing-ai-agents". This also stops paths like "../other-student".
_CLASS_ID = re.compile(r"[a-z0-9][a-z0-9-]*")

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
        if not _CLASS_ID.fullmatch(class_id):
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


def _append(system_message: SystemMessage | None, text: str) -> SystemMessage:
    """Add text to the end of the system message, keeping what is already there."""
    blocks = list(system_message.content_blocks) if system_message else []
    if blocks:
        text = "\n\n" + text
    blocks.append({"type": "text", "text": text})
    return SystemMessage(content_blocks=blocks)


class PersonaMiddleware(AgentMiddleware):
    """Middleware that adds the class persona to the system prompt of every model call.

    It reads `class_id` from the runtime context (see `agent.context.Context`).
    The same middleware runs on the main agent and on the artist subagent (D16).
    """

    def __init__(self, files: PersonaFiles) -> None:
        super().__init__()
        self.files = files

    def _with_persona(self, request: ModelRequest) -> ModelRequest:
        context = request.runtime.context if request.runtime else None
        class_id = getattr(context, "class_id", None)
        if not class_id:
            raise ValueError("PersonaMiddleware needs a runtime context with a class_id; pass context=Context(...).")
        persona = build_persona_prompt(self.files, class_id)
        return request.override(system_message=_append(request.system_message, persona))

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
