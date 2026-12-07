"""Tells the main agent and the reader where each upload came from (issue #24).

Intake writes `<semester>/<class_id>/sources.json` after every change to the class's uploads
(`intake.store.Library.write_sources`), and the policy table denies every agent write to it.
This middleware reads it on every model call and adds the list to the system prompt,
so an agent that finds two files that disagree knows which one to trust.
Each entry is checked again here: a path must be a Markdown file in this class's materials/,
named as intake names files, and a source must be one intake knows. Anything else is left out,
so a changed file can't put text into the prompt.

The source names stay inside the agents: the rule tells them to name files in plain words,
never "source level" or "tier" (decision "Who sets a source level", 2026-12-07).
"""

import json
import re
from collections.abc import Awaitable, Callable
from pathlib import Path

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse

from agent.persona import append_to_system_message
from intake.authority import STRONGEST_FIRST

SOURCES_FILE = "sources.json"
MAX_BYTES = 200_000

# Plain words for each source, for the list in the prompt.
SOURCE_WORDS = {
    "professor": "from the professor, such as the syllabus",
    "course": "course material, such as slides or a handout from the course site",
    "unknown": "origin unknown",
    "student": "the student's own notes",
}


def entry_pattern(semester: str, class_id: str) -> re.Pattern[str]:
    """A path intake can write: this class's materials/, a lowercase name of letters, digits and hyphens, .md."""
    return re.compile(rf"/{re.escape(semester)}/{re.escape(class_id)}/materials/[a-z0-9][a-z0-9-]{{0,80}}\.md")


def read_sources(root: Path, semester: str, class_id: str) -> list[tuple[str, str]]:
    """The checked (path, source) pairs from the class's sources.json, strongest first. Empty when there is none."""
    path = root / semester / class_id / SOURCES_FILE
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
            return []
        entries = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    pattern = entry_pattern(semester, class_id)
    pairs = []
    for entry in entries if isinstance(entries, list) else []:
        if not isinstance(entry, dict):
            continue
        file, source = entry.get("path"), entry.get("source")
        if isinstance(file, str) and pattern.fullmatch(file) and source in STRONGEST_FIRST:
            pairs.append((file, source))
    return sorted(pairs, key=lambda pair: STRONGEST_FIRST.index(pair[1]))


def sources_block(root: Path, semester: str, class_id: str) -> str:
    """The prompt text: where the list comes from, then one line per upload. Empty when the class has no uploads."""
    pairs = read_sources(root, semester, class_id)
    if not pairs:
        return ""
    lines = [f"Where this class's uploaded files came from, strongest first (the app writes this list in "
             f"/{semester}/{class_id}/{SOURCES_FILE}; no agent can change it):"]
    lines += [f"- {file}: {SOURCE_WORDS[source]}" for file, source in pairs]
    return "\n".join(lines)


class SourcesMiddleware(AgentMiddleware):
    """Adds the class's sources list to the system prompt of every model call, read fresh each time.

    It reads `class_id` from the runtime context, like `PersonaMiddleware`.
    The main agent and the reader both get it: the reader is the one that chooses between two files.
    """

    def __init__(self, root: Path, semester: str) -> None:
        super().__init__()
        self.root, self.semester = root, semester

    def _with_sources(self, request: ModelRequest) -> ModelRequest:
        context = request.runtime.context if request.runtime else None
        class_id = getattr(context, "class_id", None)
        block = sources_block(self.root, self.semester, class_id) if class_id else ""
        if not block:
            return request
        return request.override(system_message=append_to_system_message(request.system_message, block))

    def wrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], ModelResponse],
    ) -> ModelResponse:
        return handler(self._with_sources(request))

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        return await handler(self._with_sources(request))
