"""Dynamic per-class AI policy loading, synthesis, assignment-footer extraction, and compact prompt summaries.

Each class may have a pre-parsed `/<semester>/<class_id>/policy.json` (written by the app; no agent may write it).
When `policy.json` is absent, `load_class_policy` synthesizes a `CoursePolicy` dynamically from the class's trusted
syllabus in `materials/` (and falls back to non-boilerplate `AGENTS.md` AI policy text).

Assignment-level policy footers (`## AI policy (this assignment)`, `**AI policy:** ...`, or `<!-- ai-policy: ... -->`)
are extracted ONLY from files whose provenance in `sources.json` is `"professor"` or `"course"`, never `"unknown"`
or `"student"`.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Literal

from agent.context import CLASS_ID
from agent.persona import neutralize_tags
from agent.sources import read_sources
from webapp.courses import COURSE_CODE, read_syllabus, write_new_text

POLICY_FILE = "policy.json"
TRUSTED_SOURCES = frozenset({"professor", "course"})
VALID_STANCES: tuple[str, ...] = ("forbids", "partly", "allows", "vague")
MAX_BYTES = 200_000
MAX_OPEN_ASSIGNMENTS = 12

Stance = Literal["forbids", "partly", "allows", "vague"]

# Headings in a syllabus that hold the course AI or academic-integrity policy.
_AI_HEADING = re.compile(
    r"^#{1,6}\s+(?:(?:collaboration\s+and\s+)?(?:generative\s+)?ai\b.*|artificial\s+intelligence\b.*|"
    r"academic\s+(?:honesty|integrity)\b.*)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
_EXAM_HEADING = re.compile(
    r"^#{1,6}\s+(?:exams?|midterm(?:\s+and\s+final)?|final\s+exam|quizzes?)\b.*$",
    re.IGNORECASE | re.MULTILINE,
)
_ANY_HEADING = re.compile(r"^#{1,6}\s+", re.MULTILINE)

# Assignment-level policy footer patterns.
_FOOTER_HEADING = re.compile(
    r"^#{1,6}\s+ai\s+policy\s*\(\s*this\s+assignment\s*\)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
_FOOTER_BOLD = re.compile(
    r"^\s*\*\*ai\s+policy\s*:?\*\*\s*:?\s*(.+)$",
    re.IGNORECASE | re.MULTILINE,
)
_FOOTER_COMMENT = re.compile(
    r"<!--\s*ai-policy\s*:\s*(.*?)\s*-->",
    re.IGNORECASE | re.DOTALL,
)

# App-generated boilerplate lines in class AGENTS.md that do not state an actual syllabus policy.
_BOILERPLATE_HINTS = (
    "the syllabus in materials/ gives this class's ai policy",
    "the verified syllabus in materials/",
    "before you help with any graded work, ask the reader",
    "before helping with graded work, check that verified policy",
    "if the reader finds no policy",
    "if the syllabus ai policy is missing or ambiguous",
    "from the syllabus. follow it in every answer.",
)

# Heuristics for stance, disclosure, rules, and exam aids.
_BROAD_ALLOW = re.compile(
    r"(?:use\s+ai\s+tools?\s+in\s+any\s+way|full\s+worked\s+solutions|any\s+way\s+that\s+helps\s+you\s+learn|"
    r"ai\s+(?:tools?\s+)?(?:is|are)\s+(?:fully\s+)?(?:allowed|permitted)\s+on\s+(?:all\s+)?(?:assignments|problem\s+sets|homework))",
    re.IGNORECASE,
)
_PARTIAL_ALLOW_GRADED = re.compile(
    r"(?:may\s+use\s+ai\s+tools?\s+to\s+(?:write\s+code|generate\s+code|code|draft|solve)|"
    r"you\s+may\s+write\s+homework\s+code|"
    r"ai\s+(?:tools?\s+)?(?:is|are)\s+(?:allowed|permitted)\s+for\s+(?:homework\s+code|coding|code))",
    re.IGNORECASE,
)
_FORBID_GRADED = re.compile(
    r"(?:may\s+not\s+use\s+ai|not\s+allowed\s+to\s+use\s+ai|do\s+not\s+(?:use\s+ai|write\s+any\s+part|copy\s+anything\s+whole)|"
    r"getting\s+an\s+ai\s+tool\s+to\s+do\s+your\s+work\s+is\s+not\s+allowed|"
    r"complete\s+every\s+individual\s+assignment\s+yourself|"
    r"ai\s+(?:tools?\s+)?(?:is|are)\s+(?:not\s+allowed|prohibited|forbidden|banned)\s+on\s+(?:problem\s+sets|homework|essays|reading\s+responses|assignments|papers))",
    re.IGNORECASE,
)
_FORBID_NON_EXAM = re.compile(
    r"(?:may\s+not\s+use\s+ai\s+tools?\s+to\s+(?:solve|write|outline|rephrase|complete)|"
    r"do\s+not\s+write\s+any\s+part\s+of\s+(?:a\s+reading\s+response|an\s+essay|a\s+paper|a\s+problem\s+set|homework)|"
    r"not\s+allowed\s+on\s+(?:reading\s+responses|essays|papers|problem\s+sets|homework)|"
    r"getting\s+an\s+ai\s+tool\s+to\s+do\s+your\s+work\s+is\s+not\s+allowed|"
    r"complete\s+every\s+individual\s+assignment\s+yourself)",
    re.IGNORECASE,
)
_DISCLOSURE_RE = re.compile(
    r"(?:say\s+(?:so|how)|short\s+note|disclos(?:e|ure)|cite\s+every\s+source|acknowledge|attribute|"
    r"which\s+ai\s+tools?\s+you\s+used|at\s+the\s+(?:top|end)\s+of\s+(?:your|each|the)\s+(?:submission|problem\s+set|homework|assignment))",
    re.IGNORECASE,
)
_EXAM_AIDS_RE = re.compile(
    r"(?:closed\s+book|open\s+book|handwritten|notecard|note\s+card|cheat\s+sheet|calculator|"
    r"no\s+ai\s+tools?\s+during\s+(?:the\s+)?(?:exams?|midterm|final)|"
    r"not\s+allowed\s+during\s+(?:the\s+)?(?:exams?|midterm|final)|"
    r"do\s+not\s+help\s+during\s+(?:the\s+)?(?:exams?|midterm|final))",
    re.IGNORECASE,
)
_CATEGORY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("problem_sets", re.compile(r"\bproblem\s+sets?\b|\bpset\b", re.IGNORECASE)),
    ("homework_code", re.compile(r"\b(?:homework|hw)\b.*\bcode\b|\bcode\b.*\b(?:homework|hw)\b|\bhomework\b", re.IGNORECASE)),
    ("reading_responses", re.compile(r"\breading\s+responses?\b", re.IGNORECASE)),
    ("essays", re.compile(r"\b(?:essays?|final\s+paper|papers?|writing)\b", re.IGNORECASE)),
    ("exams", re.compile(r"\b(?:exams?|midterm|final\s+exam|quizzes?)\b", re.IGNORECASE)),
)


@dataclass
class CoursePolicy:
    """Structured per-class AI policy, loaded from policy.json or synthesized from trusted course files."""

    course: str
    class_id: str
    stance: Stance
    summary: str
    rules: dict[str, str] = field(default_factory=dict)
    disclosure_required: bool = False
    disclosure_format: str = ""
    exam_aids: str = ""
    source_file: str = ""
    assignment_footers: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any], *, default_class_id: str = "") -> CoursePolicy:
        raw_stance = str(data.get("stance", "vague")).strip().lower()
        stance: Stance = raw_stance if raw_stance in VALID_STANCES else "vague"  # type: ignore[assignment]
        raw_rules = data.get("rules")
        rules = (
            {str(k): str(v).strip() for k, v in raw_rules.items() if str(k).strip() and str(v).strip()}
            if isinstance(raw_rules, dict)
            else {}
        )
        raw_footers = data.get("assignment_footers")
        footers = (
            {str(k): str(v).strip() for k, v in raw_footers.items() if str(k).strip() and str(v).strip()}
            if isinstance(raw_footers, dict)
            else {}
        )
        return cls(
            course=str(data.get("course") or "").strip(),
            class_id=str(data.get("class_id") or default_class_id).strip(),
            stance=stance,
            summary=str(data.get("summary") or "").strip(),
            rules=rules,
            disclosure_required=bool(data.get("disclosure_required", False)),
            disclosure_format=str(data.get("disclosure_format") or "").strip(),
            exam_aids=str(data.get("exam_aids") or "").strip(),
            source_file=str(data.get("source_file") or "").strip(),
            assignment_footers=footers,
        )


def _check_class_id(class_id: str) -> str:
    if not CLASS_ID.fullmatch(class_id):
        raise ValueError(f"Invalid class_id {class_id!r}: use lowercase letters, digits, and hyphens.")
    return class_id


def policy_path(sandbox: Path, semester: str, class_id: str) -> Path:
    """Path to `<sandbox>/<semester>/<class_id>/policy.json`."""
    return sandbox / semester / _check_class_id(class_id) / POLICY_FILE


def save_course_policy(sandbox: Path, semester: str, policy: CoursePolicy) -> Path:
    """Write `policy.json` atomically into the class folder."""
    path = policy_path(sandbox, semester, policy.class_id)
    write_new_text(path, json.dumps(policy.to_dict(), indent=2, ensure_ascii=False) + "\n")
    return path


def load_policy_json(path: Path, *, default_class_id: str = "") -> CoursePolicy | None:
    """Load `CoursePolicy` from a JSON file, or None when missing, a symlink, too large, or invalid."""
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    return CoursePolicy.from_dict(data, default_class_id=default_class_id)


def _clean_block(text: str) -> str:
    lines = [line.strip() for line in text.replace("\r", "").splitlines()]
    compact = "\n".join(line for line in lines if line)
    return re.sub(r"\n{3,}", "\n\n", compact).strip()


def extract_policy_footer(text: str) -> str | None:
    """Extract an assignment-level AI policy footer, or None if none is present.

    Recognizes three standardized forms:
    - `## AI policy (this assignment)` (heading section until the next heading or EOF)
    - `**AI policy:** ...` (bold marker and its paragraph)
    - `<!-- ai-policy: ... -->` (HTML comment)
    """
    if not text:
        return None
    normalized = text.replace("\r", "")

    if match := _FOOTER_HEADING.search(normalized):
        rest = normalized[match.end():]
        next_heading = _ANY_HEADING.search(rest)
        body = rest[:next_heading.start()] if next_heading else rest
        cleaned = _clean_block(body)
        if cleaned:
            return cleaned

    if match := _FOOTER_BOLD.search(normalized):
        first = match.group(1).strip()
        tail_lines = normalized[match.end():].splitlines()
        extra: list[str] = []
        for line in tail_lines:
            stripped = line.strip()
            if not stripped or _ANY_HEADING.match(stripped):
                break
            extra.append(stripped)
        cleaned = " ".join(part for part in (first, *extra) if part).strip()
        if cleaned:
            return cleaned

    if match := _FOOTER_COMMENT.search(normalized):
        cleaned = re.sub(r"\s+", " ", match.group(1)).strip()
        if cleaned:
            return cleaned

    return None


def _read_safe_text(path: Path) -> str:
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
            return ""
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def scan_assignment_footers(sandbox: Path, semester: str, class_id: str) -> dict[str, str]:
    """Scan `materials/` for assignment-level policy footers ONLY in professor- or course-tier uploads.

    Files with provenance `"unknown"` or `"student"` (or absent from `sources.json`) are strictly ignored.
    """
    footers: dict[str, str] = {}
    for rel_path, source in read_sources(sandbox, semester, class_id):
        if source not in TRUSTED_SOURCES:
            continue
        file_path = sandbox / rel_path.lstrip("/")
        text = _read_safe_text(file_path)
        if not text:
            continue
        footer = extract_policy_footer(text)
        if footer:
            footers[PurePosixPath(rel_path).name] = footer
    return footers


def _extract_section(text: str, heading_pattern: re.Pattern[str]) -> str:
    normalized = text.replace("\r", "")
    match = heading_pattern.search(normalized)
    if not match:
        return ""
    rest = normalized[match.end():]
    next_heading = _ANY_HEADING.search(rest)
    body = rest[:next_heading.start()] if next_heading else rest
    return _clean_block(body)


def _split_sentences(text: str) -> list[str]:
    joined = re.sub(r"\s+", " ", text.replace("\n", " ")).strip()
    if not joined:
        return []
    # Strip markdown list prefixes cleanly before splitting.
    pieces = re.split(r"(?<=[.!?])\s+", joined)
    return [p.strip(" -•*") for p in pieces if p.strip(" -•*")]


def _course_from_text(text: str, semester: str, class_id: str) -> str:
    info = read_syllabus(text, semester)
    if info and info.course:
        return info.course
    for line in text.replace("\r", "").splitlines()[:20]:
        if found := COURSE_CODE.search(line):
            return f"{found.group(1)} {found.group(2)}"
    return class_id


def _infer_stance(policy_text: str) -> Stance:
    if not policy_text.strip():
        return "vague"
    broad_allow = bool(_BROAD_ALLOW.search(policy_text))
    partial_allow = bool(_PARTIAL_ALLOW_GRADED.search(policy_text))
    forbids_non_exam = bool(_FORBID_NON_EXAM.search(policy_text))
    forbids_any = bool(_FORBID_GRADED.search(policy_text))

    if broad_allow and not forbids_non_exam:
        return "allows"
    if (broad_allow or partial_allow) and forbids_non_exam:
        return "partly"
    if partial_allow:
        return "partly"
    if forbids_any:
        return "forbids"
    return "vague"


def _extract_rules(policy_text: str) -> dict[str, str]:
    sentences = _split_sentences(policy_text)
    grouped: dict[str, list[str]] = {}
    for sentence in sentences:
        for category, pattern in _CATEGORY_PATTERNS:
            if pattern.search(sentence):
                grouped.setdefault(category, []).append(sentence)
    return {category: " ".join(lines) for category, lines in grouped.items()}


def _extract_disclosure(policy_text: str) -> tuple[bool, str]:
    matches = [s for s in _split_sentences(policy_text) if _DISCLOSURE_RE.search(s)]
    if not matches:
        return False, ""
    return True, " ".join(matches)


def _extract_exam_aids(syllabus_text: str, policy_text: str) -> str:
    candidates: list[str] = []
    for match in _EXAM_HEADING.finditer(syllabus_text.replace("\r", "")):
        rest = syllabus_text.replace("\r", "")[match.end():]
        next_heading = _ANY_HEADING.search(rest)
        body = rest[:next_heading.start()] if next_heading else rest
        for sentence in _split_sentences(body):
            if _EXAM_AIDS_RE.search(sentence) and sentence not in candidates:
                candidates.append(sentence)
    for sentence in _split_sentences(policy_text):
        if _EXAM_AIDS_RE.search(sentence) and sentence not in candidates:
            candidates.append(sentence)
    return " ".join(candidates)


def _find_syllabus(sandbox: Path, semester: str, class_id: str) -> tuple[Path | None, str]:
    """Locate the class's trusted syllabus file and return `(path, virtual_source_path)`.

    When `sources.json` exists, only `"professor"` or `"course"` files are trusted (preferring `"professor"` and
    filenames containing `"syllabus"`). When `sources.json` is absent, falls back to `materials/syllabus.md`.
    """
    class_dir = sandbox / semester / class_id
    sources_path = class_dir / "sources.json"
    if sources_path.is_file() and not sources_path.is_symlink():
        trusted = [(p, s) for p, s in read_sources(sandbox, semester, class_id) if s in TRUSTED_SOURCES]
        # Prefer professor over course, and filenames containing "syllabus" first.
        ranked = sorted(
            trusted,
            key=lambda item: (0 if item[1] == "professor" else 1, 0 if "syllabus" in PurePosixPath(item[0]).name.lower() else 1),
        )
        for rel_path, _ in ranked:
            candidate = sandbox / rel_path.lstrip("/")
            if not candidate.is_symlink() and candidate.is_file():
                if "syllabus" in candidate.name.lower():
                    return candidate, rel_path
        return None, ""
    fallback = class_dir / "materials" / "syllabus.md"
    if not fallback.is_symlink() and fallback.is_file():
        return fallback, f"/{semester}/{class_id}/materials/syllabus.md"
    return None, ""


def _agents_policy_text(sandbox: Path, semester: str, class_id: str) -> tuple[str, str]:
    """Non-boilerplate `## AI policy` text from `<class>/AGENTS.md`, or `("", "")`."""
    agents_path = sandbox / semester / class_id / "AGENTS.md"
    text = _read_safe_text(agents_path)
    if not text:
        return "", ""
    section = _extract_section(text, _AI_HEADING)
    if not section:
        return "", ""
    meaningful = []
    for line in section.splitlines():
        cleaned = line.strip(" -•*")
        low = cleaned.lower()
        if not cleaned or any(hint in low for hint in _BOILERPLATE_HINTS):
            continue
        meaningful.append(cleaned)
    if not meaningful:
        return "", ""
    return " ".join(meaningful), f"/{semester}/{class_id}/AGENTS.md"


def synthesize_class_policy(sandbox: Path, semester: str, class_id: str) -> CoursePolicy:
    """Synthesize a `CoursePolicy` from the class's trusted syllabus (and non-boilerplate `AGENTS.md`)."""
    _check_class_id(class_id)
    syllabus_file, syllabus_source = _find_syllabus(sandbox, semester, class_id)
    syllabus_text = _read_safe_text(syllabus_file) if syllabus_file else ""
    agents_text = _read_safe_text(sandbox / semester / class_id / "AGENTS.md")

    course = _course_from_text(syllabus_text or agents_text, semester, class_id)
    policy_text = _extract_section(syllabus_text, _AI_HEADING) if syllabus_text else ""
    source_file = syllabus_source if policy_text else ""

    if not policy_text:
        agents_policy, agents_source = _agents_policy_text(sandbox, semester, class_id)
        if agents_policy:
            policy_text = agents_policy
            source_file = agents_source

    stance = _infer_stance(policy_text)
    if policy_text:
        summary = re.sub(r"\s+", " ", policy_text).strip()
    else:
        summary = "No verified AI policy was found in the syllabus; confirm allowed AI use with the instructor."

    rules = _extract_rules(policy_text)
    disclosure_required, disclosure_format = _extract_disclosure(policy_text)
    exam_aids = _extract_exam_aids(syllabus_text, policy_text)
    footers = scan_assignment_footers(sandbox, semester, class_id)

    return CoursePolicy(
        course=course,
        class_id=class_id,
        stance=stance,
        summary=summary,
        rules=rules,
        disclosure_required=disclosure_required,
        disclosure_format=disclosure_format,
        exam_aids=exam_aids,
        source_file=source_file or syllabus_source,
        assignment_footers=footers,
    )


def load_class_policy(sandbox: Path, semester: str, class_id: str) -> CoursePolicy:
    """Load `policy.json` if present, otherwise synthesize from trusted syllabus / `AGENTS.md`.

    Always scans `materials/` and attaches `assignment_footers` from professor- and course-tier files only.
    """
    _check_class_id(class_id)
    path = policy_path(sandbox, semester, class_id)
    policy = load_policy_json(path, default_class_id=class_id)
    if policy is None:
        return synthesize_class_policy(sandbox, semester, class_id)
    trusted_footers = scan_assignment_footers(sandbox, semester, class_id)
    if trusted_footers:
        policy.assignment_footers = {**policy.assignment_footers, **trusted_footers}
    return policy


def format_policy_block(policy: CoursePolicy) -> str:
    """Compact (~100-180 token) preloaded policy summary for the system prompt."""
    source = policy.source_file or "no verified syllabus policy found"
    label = policy.course or policy.class_id
    lines = [
        f"Preloaded class AI policy ({neutralize_tags(source)}):",
        f"- Course: {neutralize_tags(label)} | Graded-work stance: {policy.stance}",
        f"- Summary: {neutralize_tags(policy.summary)}",
    ]
    if policy.rules:
        parts = [f"{k}: {neutralize_tags(v)}" for k, v in policy.rules.items()]
        lines.append("- Rules: " + " | ".join(parts))
    if policy.disclosure_required:
        detail = f" ({neutralize_tags(policy.disclosure_format)})" if policy.disclosure_format else ""
        lines.append(f"- Disclosure: required{detail}")
    if policy.exam_aids:
        lines.append(f"- Exam aids: {neutralize_tags(policy.exam_aids)}")
    if policy.assignment_footers:
        lines.append("- Assignment-specific policies (from trusted course files):")
        for filename, footer in sorted(policy.assignment_footers.items()):
            lines.append(f"  - {neutralize_tags(filename)}: {neutralize_tags(footer)}")
    return "\n".join(lines)


def format_open_assignments(sandbox: Path, semester: str, class_id: str) -> str:
    """Compact preloaded summary of open assignments from `progress.json`, or `""` when none exists."""
    _check_class_id(class_id)
    progress_file = sandbox / semester / class_id / "progress.json"
    text = _read_safe_text(progress_file)
    if not text:
        return ""
    try:
        data = json.loads(text)
    except ValueError:
        return ""
    items = data.get("assignments")
    if not isinstance(items, list) or not items:
        return ""
    open_items = [a for a in items if isinstance(a, dict) and not a.get("done")]
    done_count = len(items) - len(open_items)
    vpath = f"/{semester}/{class_id}/progress.json"
    if not open_items:
        return f"Open assignments (from {vpath}): none ({done_count} of {len(items)} marked done)."
    lines = [f"Open assignments (from {vpath}; {len(open_items)} open, {done_count} done):"]
    for item in open_items[:MAX_OPEN_ASSIGNMENTS]:
        title = neutralize_tags(str(item.get("title") or "").strip())
        due = neutralize_tags(str(item.get("due_text") or item.get("due_date") or "").strip())
        lines.append(f"- {title} (due {due})" if due else f"- {title}")
    extra = len(open_items) - MAX_OPEN_ASSIGNMENTS
    if extra > 0:
        lines.append(f"- ... and {extra} more in {vpath}")
    return "\n".join(lines)
