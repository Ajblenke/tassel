"""The policy table for the tool gate (D35 layer A, D41).

Each row says which agent may use which tools, on which paths, and whether the call is
allowed, denied, or needs the student's approval ("ask").
Nico fills in the rows; Joseph checks each one (D41).

How a call is judged (`check`):
1. Rows are read from the top. The first row that matches the agent, the tool and the path decides.
2. If no row matches, the call is denied (fail closed). A new tool needs its own row before any agent can use it.

Paths are compared after resolving "..", "//", backslashes and letter case (`agent.folders.normalize`),
because macOS and Windows treat "AGENTS.md" and "agents.md" as the same file.
In a pattern, `*` matches within one folder, `**` matches across folders,
and a pattern ending in "/**" also matches the folder itself.
`{semester}` and `{class_id}` are filled in on every call, from the gate and the runtime context.

The gate only sees a tool's path argument. For `ls`, `glob` and `grep` over a parent folder,
Deep Agents' static `permissions` still filter what comes back (for example, `materials/`), so both layers stay.
Structured replies (`MaterialExtracts`, `ResearchReport`, `ArtifactReport`) are not tool calls
to LangChain's tool node, so the gate never sees them.
"""

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal

from agent.folders import READ_TOOLS, RUNTIME_MOUNT, WRITE_TOOLS, normalize

Action = Literal["allow", "deny", "ask"]

READ = tuple(READ_TOOLS)
WRITE = tuple(WRITE_TOOLS)
ANY_AGENT = "*"


@dataclass(frozen=True)
class Rule:
    """One row of the policy table."""

    agent: str                  # "main", "reader", "researcher", "artist", or "*" for every agent
    tools: tuple[str, ...]      # tool names this row covers
    action: Action
    paths: tuple[str, ...] = ()  # path patterns; empty means any call to these tools
    why: str = ""               # shown to the model on a deny, and to the student on an ask


@dataclass(frozen=True)
class Verdict:
    """What the gate decided about one call, and which row decided it (None when no row matched)."""

    action: Action
    reason: str
    rule: Rule | None


CLASS = "/{semester}/{class_id}"

# Every file change by any agent, and every check-off, waits for the student (2026-12-08, the only design since 2026-12-09).
ASK_WHY = "the student approves every file change"

POLICY: tuple[Rule, ...] = (
    # Deep Agents' own files: old messages and large tool results, which can hold upload text (D23).
    Rule(ANY_AGENT, READ + WRITE, "deny", (RUNTIME_MOUNT.rstrip("/"), f"{RUNTIME_MOUNT}**"),
         "the runtime's own files are private to the app"),
    # Files no agent may change, whatever else it may write.
    Rule(ANY_AGENT, WRITE, "deny", ("/**/agents.md",),
         "AGENTS.md changes only through a proposal the student approves (D17, D40)"),
    Rule(ANY_AGENT, WRITE, "deny", ("/skills/**",), "the skills ship with the app and are read only"),
    Rule(ANY_AGENT, WRITE, "deny", ("/**/glossary.md", "/**/deadlines.json"), "only the fact pipeline writes this file"),
    Rule(ANY_AGENT, WRITE, "deny", ("/**/progress.json",),
         "only the app writes progress.json, from the syllabus and the student's checkboxes"),
    Rule(ANY_AGENT, WRITE, "deny", ("/**/sources.json",),
         "only the app writes sources.json, from the uploads' records (issue #24)"),
    Rule(ANY_AGENT, WRITE, "deny", ("/**/materials", "/**/materials/**"), "only intake writes uploads"),
    # Uploads: the main agent reads its own class's uploads (2026-12-09). The reader reads them too, for deep work,
    # and its class's research notes. No agent opens another class's uploads.
    Rule("main", READ, "allow", (f"{CLASS}/materials/**",), "the main agent reads its own class's uploads"),
    Rule("reader", READ, "allow", (f"{CLASS}/materials/**", f"{CLASS}/research/**"),
         "the reader reads its class's uploads and research notes"),
    Rule(ANY_AGENT, READ, "deny", ("/**/materials", "/**/materials/**"), "an agent reads only its own class's uploads"),
    # glob and grep walk folders; over a parent folder they would reach another class's materials/.
    Rule("main", ("glob", "grep"), "allow", (f"{CLASS}/**",), "search inside the class folder"),
    Rule("main", ("glob", "grep"), "deny", ("/**",),
         "glob and grep work only inside this class's folder, so another class's uploads stay out"),
    # The main agent: the rest of the sandbox, and its subagents (D38). Every file change asks the student.
    Rule("main", WRITE, "ask", ("/**",), f"the main agent works in the sandbox; {ASK_WHY}"),
    Rule("main", READ, "allow", ("/**",), "the main agent works in the sandbox"),
    Rule("main", ("task",), "allow", (), "the main agent hands tasks to its subagents"),
    # Checking off an assignment the student says is done: the app's table, never a raw write to progress.json.
    Rule("main", ("mark_done", "mark_not_done"), "ask", (),
         f"the main agent checks off what the student says is done; {ASK_WHY}"),
    # The reader: web search for deep research, and it cites each page (Joseph, 2026-12-07). It writes nothing.
    Rule("reader", ("web_search",), "allow", (), "the reader searches the web for deep research, and cites each page"),
    # The researcher: web search and its class's research/ (D22, D24).
    Rule("researcher", ("web_search",), "allow", (), "the researcher searches the web"),
    Rule("researcher", WRITE, "ask", (f"{CLASS}/research/**",), f"the researcher keeps notes in research/; {ASK_WHY}"),
    Rule("researcher", READ, "allow", (f"{CLASS}/research/**",), "the researcher keeps notes in research/"),
    # The artist: its templates and its class's artifacts/ (D33). SafeHtmlOnly checks the page content.
    Rule("artist", READ, "allow", ("/skills/artist/**",), "the artist reads its templates"),
    Rule("artist", WRITE, "ask", (f"{CLASS}/artifacts/**",), f"the artist writes pages in artifacts/; {ASK_WHY}"),
    Rule("artist", READ, "allow", (f"{CLASS}/artifacts/**",), "the artist writes pages in artifacts/"),
)

# The argument that holds the path, for each tool that takes one.
PATH_ARGS = {**READ_TOOLS, **WRITE_TOOLS}


@lru_cache(maxsize=512)
def _compile(pattern: str) -> re.Pattern[str]:
    """Turn a path pattern into a regex. `**/` may match no folders, so "/**/x" also matches "/x"."""
    parts = re.split(r"(\*\*/|/\*\*$|\*\*|\*|\?)", normalize(pattern))
    tokens = {"**/": "(?:.*/)?", "/**": "(?:/.*)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}
    return re.compile("".join(tokens.get(p, re.escape(p)) for p in parts))


def path_matches(path: str, pattern: str) -> bool:
    return _compile(pattern).fullmatch(normalize(path)) is not None


def allowed_folders(agent: str, *, semester: str, class_id: str, policy: tuple[Rule, ...] = POLICY) -> list[str]:
    """The folders the allow rows give an agent's file tools, such as "/fall-2026/<class>/materials/".

    "/" means the whole sandbox. A real model can't guess these paths, so the gate tells the agent.
    """
    folders: list[str] = []
    for rule in policy:
        if rule.action != "allow" or rule.agent not in (agent, ANY_AGENT) or not set(rule.tools) & set(PATH_ARGS):
            continue
        for pattern in rule.paths:
            folder = pattern.format(semester=semester, class_id=class_id).removesuffix("**").rstrip("/") + "/"
            if folder not in folders:
                folders.append(folder)
    return folders


def check(
    agent: str,
    tool: str,
    args: dict,
    *,
    semester: str,
    class_id: str,
    policy: tuple[Rule, ...] = POLICY,
) -> Verdict:
    """Judge one tool call against the table. Pure: no files, no model, easy to test row by row."""
    path = None
    if tool in PATH_ARGS:
        path = str(args.get(PATH_ARGS[tool]) or "/")
    for rule in policy:
        if rule.agent not in (agent, ANY_AGENT) or tool not in rule.tools:
            continue
        if rule.paths:
            if path is None:
                continue
            patterns = [p.format(semester=semester, class_id=class_id) for p in rule.paths]
            if not any(path_matches(path, p) for p in patterns):
                continue
        return Verdict(rule.action, rule.why, rule)
    where = f" on {path}" if path is not None else ""
    return Verdict("deny", f"no rule lets the {agent} use {tool}{where}", None)
