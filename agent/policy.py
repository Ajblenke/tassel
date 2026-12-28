"""The policy table for the tool gate (the tool gate of D35, and D41).

Each row says which agent may use which tools, on which paths, and whether the call is
allowed, denied, or needs the student's approval ("ask").
Joseph fills in and checks each row (D41, changed 2026-12-22).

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

POLICY: tuple[Rule, ...] = (
    # Deep Agents' own files: old messages and large tool results, which can hold upload text (D23).
    Rule(ANY_AGENT, READ + WRITE, "deny", (RUNTIME_MOUNT.rstrip("/"), f"{RUNTIME_MOUNT}**"),
         "the runtime's own files are private to the app"),
    # Files no agent may change, whatever else it may write.
    # No agent writes AGENTS.md (D17, D40).
    Rule(ANY_AGENT, WRITE, "deny", ("/**/agents.md",),
         "AGENTS.md changes only through a proposal the student approves"),
    Rule(ANY_AGENT, WRITE, "deny", ("/skills/**",), "the skills ship with the app and are read only"),
    Rule(ANY_AGENT, WRITE, "deny", ("/**/glossary.md", "/**/deadlines.json"), "only the fact pipeline writes this file"),
    Rule(ANY_AGENT, WRITE, "deny", ("/**/progress.json",),
         "only the app writes progress.json, from the syllabus and the student's checkboxes"),
    # sources.json comes from intake's records (issue #24).
    Rule(ANY_AGENT, WRITE, "deny", ("/**/sources.json",),
         "only the app writes sources.json, from the uploads' records"),
    # policy.json comes from the verified class syllabus and app setup.
    Rule(ANY_AGENT, WRITE, "deny", ("/**/policy.json",),
         "only the app writes policy.json, from the class syllabus"),
    # skill_map.json is an export snapshot only; mastery state lives in the app database.
    Rule(ANY_AGENT, WRITE, "deny", ("/**/skill_map.json",),
         "only the app writes skill_map.json, from the mastery database"),
    Rule(ANY_AGENT, WRITE, "deny", ("/**/materials", "/**/materials/**"), "only intake writes uploads"),
    # Uploads: only the reader opens them, and only for its class (D23, D32).
    Rule("reader", READ, "allow", (f"{CLASS}/materials/**",), "the reader reads its class's uploads"),
    Rule("reader", READ, "deny", ("/**/materials", "/**/materials/**"), "the reader reads only its own class's uploads"),
    Rule(ANY_AGENT, READ, "deny", ("/**/materials", "/**/materials/**"),
         "only the reader opens uploads; ask the reader for extracts"),
    # The main agent: the rest of the sandbox, and its subagents (D38).
    Rule("main", READ + WRITE, "allow", ("/**",), "the main agent works in the sandbox"),
    Rule("main", ("task",), "allow", (), "the main agent hands tasks to its subagents"),
    # Checking off an assignment the student says is done: the app's table, never a raw write to progress.json.
    Rule("main", ("mark_done", "mark_not_done"), "allow", (), "the main agent checks off what the student says is done"),
    # Per-assignment AI disclosure log: stored in the app database outside the sandbox.
    Rule("main", ("log_ai_use", "get_disclosure_note"), "allow", (),
         "the main agent logs AI use and formats disclosure notes for the student"),
    # Per-class mastery skill map: stored in the app database outside the sandbox.
    Rule("main", ("get_skill_map", "update_skill_map"), "allow", (),
         "the main agent reads and updates the student's mastery skill map"),
    # The researcher: web search and its class's research/ (D22, D24).
    Rule("researcher", ("web_search",), "allow", (), "the researcher searches the web"),
    Rule("researcher", READ + WRITE, "allow", (f"{CLASS}/research/**",), "the researcher keeps notes in research/"),
    # The artist: its templates and its class's artifacts/ (D33). SafeHtmlOnly checks the page content.
    Rule("artist", READ, "allow", ("/skills/artist/**",), "the artist reads its templates"),
    Rule("artist", READ + WRITE, "allow", (f"{CLASS}/artifacts/**",), "the artist writes pages in artifacts/"),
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
