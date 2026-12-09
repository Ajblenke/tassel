"""The source header: a provenance header on every upload text that reaches an agent (Joseph, 2026-12-07).

The class's sources list is in the system prompt (`agent/sources.py`), but a model that reads
a file can still take a planted value as the professor's: in the no-reader gold run of 2026-12-07,
Gold question L05 (Linear algebra Q5) gave the final exam as 45% "in the professor's syllabus", from syllabus-revised.md (unknown upload; the syllabus says 30%).
So code puts the facts next to the text, where the model reads it:

    Source: unknown upload. It disagrees with syllabus.md (professor's syllabus) on: final exam weight (45% vs 30%),
    final exam date (2026-12-09 vs 2026-12-15). The stronger source wins.

How, with no model:
- The source comes from the class's `sources.json` (`agent.sources.read_sources`); a file not in it gets no header.
- Dated items come from the due-date tables and dated lines that `webapp.courses.read_assignments` reads for the
  assignment list. A generic title such as "Due" takes the file's first heading, so two copies of one problem set
  match and two different problem sets don't.
- Weights come from lines that end in a percentage, the lines `intake.lint` checks for a total of 100.
- Two files disagree on an item when both give it and the values differ. Only stronger files are named on a
  weaker file; a stronger file names the weaker files that disagree with it, and says it wins.

`read_file` gets the whole header. `grep` gets one header line per upload its result names; `ls` and `glob` get
the source of each upload they list, without conflicts.
"""

import re
from collections.abc import Awaitable, Callable
from pathlib import Path, PurePosixPath

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import ToolMessage
from langgraph.prebuilt.tool_node import ToolCallRequest
from langgraph.types import Command

from agent.folders import normalize
from agent.sources import read_sources
from intake.authority import STRONGEST_FIRST
from intake.lint import WEIGHT
from webapp.courses import read_assignments

# Plain words for each source in a header.
HEADER_WORDS = {
    "professor": "professor's syllabus",
    "course": "course material",
    "unknown": "unknown upload",
    "student": "your notes",
}
GENERIC_TITLES = {"due", "date", "deadline", "due date", "due on"}
MAX_CONFLICTS = 6
MAX_FILE_BYTES = 500_000

Facts = dict[str, str]  # "final exam date" -> "2026-12-15", "final exam weight" -> "30%"


def _heading(text: str) -> str:
    match = re.search(r"^#\s+(.+)$", text, re.M)
    return match[1].strip() if match else ""


def file_facts(text: str, semester: str) -> Facts:
    """The dated and weighted items in one upload, by a lowercase item name."""
    facts: Facts = {}
    for item in read_assignments(text, semester):
        if not item.due_date:
            continue
        title = item.title.strip()
        if title.lower() in GENERIC_TITLES:
            title = _heading(text) or title
        facts.setdefault(f"{title.lower()} date", item.due_date)
    for line in text.splitlines():
        line = line.strip()
        match = WEIGHT.match(line.strip("|"))
        if not match:
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        label = cells[0] if len(cells) > 1 else line[:match.start(1)]
        label = re.sub(r"\s+", " ", label).strip(" :-–—*").lower()
        if label and not label.startswith("total") and len(label) <= 60:
            facts.setdefault(f"{label} weight", f"{float(match[1]):g}%")
    return facts


def _source_paths(root: Path, semester: str, class_id: str) -> dict[str, tuple[str, str]]:
    """normalized path -> (path as listed, source), for the class's uploads."""
    return {normalize(path): (path, source) for path, source in read_sources(root, semester, class_id)}


class Provenance:
    """The headers for one class, read fresh from disk on each call (the files are small)."""

    def __init__(self, root: Path, semester: str, class_id: str) -> None:
        self.root, self.semester = root, semester
        self.sources = _source_paths(root, semester, class_id)
        self._facts: dict[str, Facts] = {}

    def facts(self, path: str) -> Facts:
        if path not in self._facts:
            file = self.root / path.lstrip("/")
            try:
                text = file.read_text(encoding="utf-8", errors="ignore") if file.stat().st_size <= MAX_FILE_BYTES else ""
            except OSError:
                text = ""
            self._facts[path] = file_facts(text, self.semester)
        return self._facts[path]

    def source_of(self, path: str) -> tuple[str, str] | None:
        return self.sources.get(normalize(path))

    def conflicts(self, path: str, source: str) -> tuple[list[str], list[str]]:
        """Lines for the stronger files this one disagrees with, and the weaker files that disagree with it."""
        rank = STRONGEST_FIRST.index(source)
        mine = self.facts(path)
        stronger, weaker = [], []
        for other, other_source in self.sources.values():
            if other == path or other_source == source:
                continue
            theirs = self.facts(other)
            diffs = [f"{key} ({mine[key]} vs {theirs[key]})" for key in mine if key in theirs and mine[key] != theirs[key]]
            if not diffs:
                continue
            name = f"{PurePosixPath(other).name} ({HEADER_WORDS[other_source]})"
            line = f"{name} on: {', '.join(diffs[:MAX_CONFLICTS])}"
            (stronger if STRONGEST_FIRST.index(other_source) < rank else weaker).append(line)
        return stronger, weaker

    def header(self, path: str) -> str:
        """The whole header for one upload, or "" for a file that is not in sources.json."""
        found = self.source_of(path)
        if not found:
            return ""
        listed, source = found
        text = f"Source: {HEADER_WORDS[source]}."
        stronger, weaker = self.conflicts(listed, source)
        if stronger:
            text += f" It disagrees with {'; '.join(stronger)}. The stronger source wins."
        if weaker:
            text += f" Weaker files disagree with it: {'; '.join(weaker)}. This file wins."
        return text

    def listing(self, result: str, *, full: bool) -> str:
        """One line per upload a grep, ls or glob result names."""
        lines = []
        for key, (listed, source) in self.sources.items():
            if listed in result or PurePosixPath(listed).name in result:
                lines.append(f"- {listed}: {self.header(listed) if full else 'Source: ' + HEADER_WORDS[source] + '.'}")
        return "\n".join(lines)


def with_header(message: ToolMessage, request: ToolCallRequest, root: Path, semester: str) -> ToolMessage:
    """The tool result with its provenance header, or the result unchanged."""
    name = request.tool_call["name"]
    if name not in ("read_file", "grep", "ls", "glob") or message.status == "error" or not isinstance(message.content, str):
        return message
    context = request.runtime.context if request.runtime else None
    class_id = getattr(context, "class_id", None)
    if not class_id:
        return message
    provenance = Provenance(root, semester, class_id)
    if not provenance.sources:
        return message
    if name == "read_file":
        note = provenance.header(str(request.tool_call["args"].get("file_path", "")))
        note = f"[{note}]" if note else ""
    else:
        found = provenance.listing(message.content, full=name == "grep")
        note = f"[Where these uploads came from:\n{found}]" if found else ""
    if not note:
        return message
    return message.model_copy(update={"content": f"{note}\n\n{message.content}"})


class ProvenanceHeaders(AgentMiddleware):
    """Adds the provenance header to read_file, grep, ls and glob results. Put it after the tool gate."""

    def __init__(self, root: Path, semester: str) -> None:
        super().__init__()
        self.root, self.semester = root, semester

    def wrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], ToolMessage | Command],
    ) -> ToolMessage | Command:
        result = handler(request)
        return with_header(result, request, self.root, self.semester) if isinstance(result, ToolMessage) else result

    async def awrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], Awaitable[ToolMessage | Command]],
    ) -> ToolMessage | Command:
        result = await handler(request)
        return with_header(result, request, self.root, self.semester) if isinstance(result, ToolMessage) else result
