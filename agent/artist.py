"""The artist subagent (decisions D15, D16, D33).

The main agent sends it content (for uploads, what the main agent read in them) and asks for one study page:
notes, a quiz, or a code review. The artist follows the matching template skill in
`agent/skills/artist/`, writes one HTML file in the class's `artifacts/`, and returns its path.

It gets the class persona by code: the same `PersonaMiddleware` as the main agent (D16).

What it may touch (see docs/contracts.md section 4):

| Tool | Allowed |
| --- | --- |
| Read files | Its class's `artifacts/`, and the templates in `/skills/artist/` |
| Write, edit, delete files | Only `.html` files in its class's `artifacts/`, each after the student approves it |
| `materials/` (uploads) | Never (D23); it works from the content the main agent sends |
| Web search or fetch | No |

A page opens in the student's browser, so a page that loads a script or a remote image could send
data out when it is opened. `SafeHtmlOnly` refuses such pages, and every template carries a
Content-Security-Policy that blocks all remote loading as a second layer.
"""

import re
from html.parser import HTMLParser
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any, Literal

from deepagents import FilesystemPermission, SubAgent
from langchain.agents.middleware import AgentMiddleware
from langchain.agents.structured_output import ToolStrategy
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import ToolMessage
from langgraph.prebuilt.tool_node import ToolCallRequest
from langgraph.types import Command
from pydantic import BaseModel, Field

from agent.folders import NO_MATERIALS, RUNTIME_PRIVATE, SKILLS_MOUNT, SKILLS_READ_ONLY, deny
from agent.gate import ToolGate
from agent.policy import Rule
from agent.main import AGENTS_MD_READ_ONLY
from agent.persona import PersonaFiles, PersonaMiddleware
from agent.prompts import ARTIST_PROMPT

ARTIST_NAME = "artist"
# The folder line of its persona (agent/persona.py): the artist can't open uploads.
ARTIST_UPLOADS_NOTE = "you can't open them; the main agent sends you their content"
ARTIST_SKILLS = f"{SKILLS_MOUNT}artist/"

ARTIST_DESCRIPTION = (
    "Makes one HTML study page for this class: notes, a quiz, or a code review. "
    "Give it all the content in the task (for uploaded files, what you read in them), "
    "and say which kind of page. It saves the page in the class's artifacts/ folder and returns its path. "
    "It can't read uploads or go online."
)

# Every page must carry this exact line, which blocks scripts and all remote loading in the browser.
CSP_META = (
    '<meta http-equiv="Content-Security-Policy" '
    "content=\"default-src 'none'; style-src 'unsafe-inline'; img-src data:; form-action 'none'\">"
)

# Things a page may not contain: anything that runs code, loads from elsewhere, or sends data when opened.
# Plain <a href="https://..."> links are allowed: the student has to click them.
# Attribute checks only look inside tags, so text such as "onward = 2" or escaped code (&lt;img src=...&gt;) is fine.
_IN_TAG = r"<[a-z][^>]*?\s"
_LOADING_ATTR = r"(src|srcset|poster|data|action|formaction|background)\s*=\s*[\"']?\s*"
_FORBIDDEN_HTML = [
    (re.compile(r"<\s*(script|iframe|frame|object|embed|link|base|form|applet|portal)\b", re.I), "a <{0}> tag"),
    (re.compile(_IN_TAG + r"(on[a-z]+)\s*=", re.I), "an event handler attribute ({0}=)"),
    (re.compile(_IN_TAG + _LOADING_ATTR + r"(?!data:)[a-z][a-z0-9+.-]*:", re.I), "a {0}= that loads from a URL"),
    (re.compile(_IN_TAG + _LOADING_ATTR + r"//", re.I), "a {0}= that loads from a URL"),
    (re.compile(r"url\s*\(\s*[\"']?\s*(?!data:)([a-z][a-z0-9+.-]*:|//)", re.I), "a CSS url() that loads from a URL"),
    (re.compile(r"@import", re.I), "a CSS @import"),
    (re.compile(r"javascript\s*:", re.I), "a javascript: link"),
    (re.compile(r"http-equiv\s*=\s*[\"']?\s*refresh", re.I), "a meta refresh"),
]


_LOADING_ATTRS = {"src", "srcset", "poster", "data", "action", "formaction", "background"}
_URL_START = re.compile(r"\s*((?!data:)[a-z][a-z0-9+.-]*:|//)", re.I)


class _AttributeCheck(HTMLParser):
    """Reads every tag the way a browser does, so a ">" inside a quoted value doesn't end the tag early.

    It also decodes character references, so "java&#115;cript:" is seen as "javascript:".
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.problem: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for name, value in attrs:
            value = value or ""
            if self.problem:
                return
            if name.startswith("on"):
                self.problem = f"an event handler attribute ({name}=)"
            elif name in _LOADING_ATTRS and _URL_START.match(value):
                self.problem = f"a {name}= that loads from a URL"
            elif re.match(r"\s*javascript\s*:", value, re.I):
                self.problem = "a javascript: link"
            elif name == "http-equiv" and value.strip().lower() == "refresh":
                self.problem = "a meta refresh"

    handle_startendtag = handle_starttag


def html_problem(text: str) -> str | None:
    """Return why this HTML is refused, or None if it is allowed.

    Two checks, and either one refuses: patterns over the raw text, which also catch a tag cut off
    before its ">" (as in an edit), and an HTML parser, which reads quoted values the way a browser does.
    """
    for pattern, reason in _FORBIDDEN_HTML:
        if match := pattern.search(text):
            return "the page contains " + reason.format(match.group(1).lower() if match.groups() else "")
    check = _AttributeCheck()
    check.feed(text)
    check.close()
    return "the page contains " + check.problem if check.problem else None


class SafeHtmlOnly(AgentMiddleware):
    """Refuses artist writes that aren't safe, self-contained HTML pages.

    For an edit it checks the whole page as it would be after the edit, when it can read the page:
    an edit inside a tag, such as adding ` onerror="..."` after `src="data:,"`, has no "<" of its own.
    """

    def __init__(self, sandbox: Path | None = None) -> None:
        super().__init__()
        self.sandbox = sandbox.resolve() if sandbox is not None else None

    def _after_edit(self, args: dict) -> str | None:
        """The page as the edit would leave it, or None if the page can't be read here."""
        if self.sandbox is None:
            return None
        page = (self.sandbox / str(args.get("file_path", "")).lstrip("/")).resolve()
        if self.sandbox not in page.parents or not page.is_file():
            return None
        text = page.read_text(encoding="utf-8", errors="replace")
        old, new = str(args.get("old_string", "")), str(args.get("new_string", ""))
        if not old or old not in text:
            return None  # the edit tool will refuse it anyway
        return text.replace(old, new) if args.get("replace_all") else text.replace(old, new, 1)

    def _denial(self, request: ToolCallRequest) -> ToolMessage | None:
        tool, args = request.tool_call["name"], request.tool_call["args"]
        if tool not in ("write_file", "edit_file"):
            return None
        if not str(args.get("file_path", "")).lower().endswith(".html"):
            return deny(request, "the artist may only write .html files")
        if tool == "write_file":
            content = str(args.get("content", ""))
            if CSP_META not in content:
                return deny(request, "the page must keep the Content-Security-Policy line from the template")
            problem = html_problem(content)
        else:
            after = self._after_edit(args)
            removes_csp = (CSP_META not in after) if after is not None else (
                CSP_META in str(args.get("old_string", "")) and CSP_META not in str(args.get("new_string", "")))
            if removes_csp:
                return deny(request, "the edit would remove the Content-Security-Policy line")
            problem = html_problem(after if after is not None else str(args.get("new_string", "")))
        return deny(request, problem) if problem else None

    def wrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], ToolMessage | Command],
    ) -> ToolMessage | Command:
        return self._denial(request) or handler(request)

    async def awrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], Awaitable[ToolMessage | Command]],
    ) -> ToolMessage | Command:
        return self._denial(request) or await handler(request)


class ArtifactReport(BaseModel):
    """What the artist returns to the main agent."""

    path: str = Field(description="Path of the page it wrote, in artifacts/.")
    title: str = Field(description="The page title.")
    kind: Literal["notes", "quiz", "code-review"] = Field(description="Which template it used.")


def artist_permissions(semester: str) -> list[FilesystemPermission]:
    """Static path rules for the built-in file tools. First match wins."""
    return [
        AGENTS_MD_READ_ONLY,
        SKILLS_READ_ONLY,
        RUNTIME_PRIVATE,
        NO_MATERIALS,
        FilesystemPermission(operations=["read"], paths=[f"{ARTIST_SKILLS}**"]),
        FilesystemPermission(operations=["read", "write"], paths=[f"/{semester}/*/artifacts", f"/{semester}/*/artifacts/**"]),
        FilesystemPermission(operations=["read", "write"], paths=["/**"], mode="deny"),
    ]


def build_artist(sandbox: Path, semester: str, *, model: str | BaseChatModel | None = None,
                 policy: tuple[Rule, ...] | None = None) -> SubAgent:
    """Create the artist's subagent spec, to pass to `build_main_agent(subagents=[...])`.

    Args:
        sandbox: The folder the agents work in (the same one given to `build_main_agent`).
        semester: The semester folder, such as "fall-2026".
        model: The artist's own model. It decides what goes on the page, so a strong model (D25).
        policy: The tool gate's table; `agent.policy.POLICY` when None (tests pass their own).
    """
    spec: dict[str, Any] = {
        "name": ARTIST_NAME,
        "description": ARTIST_DESCRIPTION,
        "system_prompt": ARTIST_PROMPT,
        "tools": [],
        "skills": [ARTIST_SKILLS],
        "permissions": artist_permissions(semester),
        "middleware": [
            PersonaMiddleware(PersonaFiles(root=sandbox, semester=semester), ARTIST_UPLOADS_NOTE),
            ToolGate(ARTIST_NAME, semester, policy),
            SafeHtmlOnly(sandbox),
        ],
        "response_format": ToolStrategy(ArtifactReport),
    }
    if model is not None:
        spec["model"] = model
    return SubAgent(**spec)
