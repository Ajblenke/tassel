"""Builds the main agent the student talks to (decisions D13 and D14).

One agent serves every class.
Each class chat is its own thread (`thread_id_for`), and `PersonaMiddleware`
puts that class's persona into the system prompt on every model call.

The main agent reads its own class's uploads itself, and every file change waits for the student's approval
(Joseph and Nico, 2026-12-07 and 2026-12-08; the only design since 2026-12-09).
This breaks the rule of two (D23, D32): the agent that reads untrusted upload text can also write files
and hand tasks to the researcher (web) and the artist. To make up for part of that:

- The policy table (`agent.policy.POLICY`) lets it read only its own class's `materials/`,
  and its `glob` and `grep` stay inside the class folder, so another class's uploads stay out.
- Every write or edit by any agent, and `mark_done` and `mark_not_done`, is an "ask":
  the tool gate pauses the turn with a `ToolApprovalRequest` until the student answers.
- The static Deep Agents rule keeps the write deny on `materials/` and drops the read deny (`NO_MATERIALS_WRITE`).
- The copy limit runs on its final answer (`agent.copy_limit.CopyLimit`), against its class's uploads.
- The reader stays, for deep work only (`agent/reader.py`).
"""

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from deepagents import (
    FilesystemPermission,
    GeneralPurposeSubagentProfile,
    HarnessProfile,
    SubAgent,
    create_deep_agent,
    register_harness_profile,
)
from deepagents._models import get_model_provider, resolve_model
from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend
from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Checkpointer

from agent.context import Context, check_semester
from agent.copy_limit import CopyLimit
from agent.folders import NO_MATERIALS_WRITE, RUNTIME_MOUNT, RUNTIME_PRIVATE, SKILLS_MOUNT, SKILLS_READ_ONLY
from agent.gate import ToolGate
from agent.persona import PersonaFiles, PersonaMiddleware
from agent.prompts import BASE_RULES, PROGRESS_RULES
from agent.provenance import ProvenanceHeaders
from agent.sources import SourcesMiddleware
from agent.timing import StepTimer

# No agent may write, edit, or delete any AGENTS.md (memory-design.md section 4 and D14).
# This covers Deep Agents' built-in file tools only; a shell or custom tool would need its own check.
# The pattern matches the name in any letter case. Deep Agents matches paths case-sensitively,
# but macOS and Windows treat "agents.md" and "AGENTS.md" as the same file, so an exact
# "/**/AGENTS.md" would let a write to "agents.md" overwrite the persona there.
AGENTS_MD_READ_ONLY = FilesystemPermission(
    operations=["write"], paths=["/**/[Aa][Gg][Ee][Nn][Tt][Ss].[Mm][Dd]"], mode="deny"
)


# Template skills that ship with the app, such as the artist's page templates.
SKILLS_DIR = Path(__file__).parent / "skills"


def _without_general_purpose_subagent(model: str | BaseChatModel) -> BaseChatModel:
    """Turn off Deep Agents' default `general-purpose` subagent for this model's provider (A4/P1).

    That subagent has the main agent's file tools but no class persona and no rules of its own.
    The only switch in deepagents 0.7.41 is a harness profile, registered per provider
    for the whole process. The two helpers come from a private module, so a version
    bump may move them; the tests catch that.
    """
    resolved = resolve_model(model)
    provider = get_model_provider(resolved)
    if not provider:
        raise ValueError(f"Can't tell the provider of {resolved!r}, so the general-purpose subagent can't be turned off.")
    register_harness_profile(provider, HarnessProfile(general_purpose_subagent=GeneralPurposeSubagentProfile(enabled=False)))
    return resolved


def build_backend(sandbox: Path) -> CompositeBackend:
    """The sandbox at "/", the app's skills at "/skills/", and Deep Agents' own files at "/.runtime/".

    Deep Agents writes old messages, large tool results and binary content under `artifacts_root`
    by calling the backend directly, so the tool gate never sees those writes.
    `StateBackend` keeps them in the chat's state, which the checkpointer saves in the SQLite file:
    out of the sandbox, and one set per class chat. A subagent's state files are copied back to
    the main agent's state, so the gate and `RUNTIME_PRIVATE` also keep every agent from reading them.
    Subagents share this backend.
    """
    return CompositeBackend(
        default=FilesystemBackend(root_dir=sandbox, virtual_mode=True),
        routes={
            SKILLS_MOUNT: FilesystemBackend(root_dir=SKILLS_DIR, virtual_mode=True),
            RUNTIME_MOUNT: StateBackend(),
        },
        artifacts_root=RUNTIME_MOUNT,
    )


def thread_id_for(context: Context, semester: str) -> str:
    """One thread per student, semester, and class, so each class keeps its own history.

    The semester is in the key so a class ID used in two semesters gets two chats.
    Pass the same semester the agent was built with.
    """
    return f"{context.student_id}:{check_semester(semester)}:{context.class_id}"


def _timed(spec: SubAgent) -> SubAgent:
    """The subagent spec with StepTimer first in its middleware, so a trace can time its steps."""
    if "runnable" in spec:
        return spec
    return {**spec, "middleware": [StepTimer(), *spec.get("middleware", [])]}  # type: ignore[typeddict-item]


def build_main_agent(
    model: str | BaseChatModel,
    sandbox: Path,
    semester: str,
    *,
    subagents: Sequence[SubAgent] = (),
    tools: Sequence[BaseTool] = (),
    checkpointer: Checkpointer | None = None,
    guard: Any = None,
) -> Any:
    """Create the main agent.

    Args:
        model: A LangChain model or a "provider:model" string such as "openai:gpt-5.6-luna".
        sandbox: The folder the agent works in. Its file tools can't reach outside it.
        semester: The semester folder inside the sandbox, such as "fall-2026".
        subagents: Subagent specs: the reader, researcher and artist (`agent.chat.build_subagents`).
        tools: The main agent's own tools, such as `mark_done` (`agent.progress`). Subagents never get them.
            With `mark_done`, the prompt also gets `PROGRESS_RULES`.
        checkpointer: Where threads are saved. In memory by default (tests);
            the app passes `agent.storage.open_checkpointer` so chats survive a restart (D43).
        guard: The layer B prototype in `agent/guard.py` (an `agent.guard.Guard`):
            a guard model screens file and web text, and checks web searches and writes. Pass the same guard
            to `agent.chat.build_subagents`. None leaves it off.
    """
    extra: list[Any] = [CopyLimit(sandbox, semester)]
    if guard is not None:
        from agent.guard import ToolResultGuard

        extra = [ToolResultGuard(guard, "main", starts_turns=True), *extra]
    return create_deep_agent(
        model=_without_general_purpose_subagent(model),
        system_prompt=BASE_RULES + ("\n\n" + PROGRESS_RULES if any(t.name == "mark_done" for t in tools) else ""),
        middleware=[StepTimer(), PersonaMiddleware(PersonaFiles(root=sandbox, semester=semester)),
                    SourcesMiddleware(sandbox, semester), ToolGate("main", semester, guard=guard),
                    ProvenanceHeaders(sandbox, semester), *extra],
        tools=list(tools) or None,
        subagents=[_timed(spec) for spec in subagents] or None,
        backend=build_backend(sandbox),
        # A second layer under the tool gate: Deep Agents' static path rules, which also filter
        # what ls, glob and grep return. Writes to uploads stay denied; reads are left to the gate.
        permissions=[AGENTS_MD_READ_ONLY, SKILLS_READ_ONLY, NO_MATERIALS_WRITE, RUNTIME_PRIVATE],
        context_schema=Context,
        checkpointer=checkpointer if checkpointer is not None else InMemorySaver(),
    )
