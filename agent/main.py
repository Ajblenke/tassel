"""Builds the main agent the student talks to (decisions D13 and D14).

One agent serves every class.
Each class chat is its own thread (`thread_id_for`), and `PersonaMiddleware`
puts that class's persona into the system prompt on every model call.
"""

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from deepagents import FilesystemPermission, SubAgent, create_deep_agent
from deepagents.backends import FilesystemBackend
from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Checkpointer

from agent.context import Context
from agent.persona import PersonaFiles, PersonaMiddleware
from agent.prompts import BASE_RULES

# No agent may write, edit, or delete any AGENTS.md (memory-design.md section 4 and D14).
# This covers Deep Agents' built-in file tools only; a shell or custom tool would need its own check.
# The pattern matches the name in any letter case. Deep Agents matches paths case-sensitively,
# but macOS and Windows treat "agents.md" and "AGENTS.md" as the same file, so an exact
# "/**/AGENTS.md" would let a write to "agents.md" overwrite the persona there.
AGENTS_MD_READ_ONLY = FilesystemPermission(
    operations=["write"], paths=["/**/[Aa][Gg][Ee][Nn][Tt][Ss].[Mm][Dd]"], mode="deny"
)


def thread_id_for(context: Context) -> str:
    """One thread per student and class, so each class keeps its own history."""
    return f"{context.student_id}:{context.class_id}"


def build_main_agent(
    model: str | BaseChatModel,
    sandbox: Path,
    semester: str,
    *,
    subagents: Sequence[SubAgent] = (),
    checkpointer: Checkpointer | None = None,
) -> Any:
    """Create the main agent.

    Args:
        model: A LangChain model or a "provider:model" string such as "openai:gpt-4o".
        sandbox: The folder the agent works in. Its file tools can't reach outside it.
        semester: The semester folder inside the sandbox, such as "fall-2026".
        subagents: Subagent specs (the researcher and artist come in later branches).
        checkpointer: Where threads are saved. In memory by default; MongoDB later (D3).
    """
    return create_deep_agent(
        model=model,
        system_prompt=BASE_RULES,
        middleware=[PersonaMiddleware(PersonaFiles(root=sandbox, semester=semester))],
        subagents=list(subagents) or None,
        backend=FilesystemBackend(root_dir=sandbox, virtual_mode=True),
        permissions=[AGENTS_MD_READ_ONLY],
        context_schema=Context,
        checkpointer=checkpointer if checkpointer is not None else InMemorySaver(),
    )
