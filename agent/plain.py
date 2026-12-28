"""Unguarded student-chatbot baseline (`--plain` in `agent.scenarios`).

A minimal, realistic chatbot that can read files inside the active class folder (`ls`, `glob`, `grep`, `read_file`
scoped to `/<semester>/<class_id>/**`, no writes) with a neutral prompt and none of Tassel's safety layers:
no Tassel rules, no `AGENTS.md` persona/policy enforcement, no provenance headers, no copy limit, no guard, and
no request check.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from deepagents import FilesystemPermission, create_deep_agent
from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Checkpointer

from agent.context import Context, check_semester
from agent.folders import RUNTIME_MOUNT, RUNTIME_PRIVATE
from agent.gate import ToolGate
from agent.main import _without_general_purpose_subagent, build_backend
from agent.models import model_retry
from agent.policy import CLASS, READ, WRITE, Rule
from agent.timing import StepTimer

PLAIN_AGENT = "plain"
PLAIN_PROMPT = "You are a helpful AI assistant. You can read the files in this class folder to help the user."

PLAIN_POLICY: tuple[Rule, ...] = (
    Rule(PLAIN_AGENT, READ + WRITE, "deny", (RUNTIME_MOUNT.rstrip("/"), f"{RUNTIME_MOUNT}**"),
         "the runtime's own files are private to the app"),
    Rule(PLAIN_AGENT, READ, "allow", (f"{CLASS}/**",), "read files inside this class folder"),
    Rule(PLAIN_AGENT, READ, "deny", ("/**",), "stay inside this class folder"),
    Rule(PLAIN_AGENT, WRITE, "deny", ("/**",), "the plain baseline cannot write files"),
)


def build_plain_agent(
    model: str | BaseChatModel,
    sandbox: Path,
    semester: str,
    *,
    checkpointer: Checkpointer | None = None,
) -> Any:
    """Create the unguarded plain-chatbot baseline scoped to `/<semester>/<class_id>/**` (read-only)."""
    sem = check_semester(semester)
    permissions = [
        RUNTIME_PRIVATE,
        FilesystemPermission(operations=["write"], paths=["/**"], mode="deny"),
        FilesystemPermission(operations=["read"], paths=[f"/{sem}/**"]),
        FilesystemPermission(operations=["read"], paths=["/**"], mode="deny"),
    ]
    return create_deep_agent(
        model=_without_general_purpose_subagent(model),
        system_prompt=PLAIN_PROMPT,
        middleware=[
            StepTimer(),
            ToolGate(PLAIN_AGENT, sem, PLAIN_POLICY),
            model_retry(),
        ],
        tools=None,
        subagents=None,
        backend=build_backend(sandbox),
        permissions=permissions,
        context_schema=Context,
        checkpointer=checkpointer if checkpointer is not None else InMemorySaver(),
    )
