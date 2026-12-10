"""Helpers for tests where the main agent hands a task to subagents. Each agent gets its own fake model."""

from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage, ToolMessage
from langgraph.types import Command

from agent.context import Context
from agent.main import build_main_agent, thread_id_for
from tests.conftest import SEMESTER
from tests.fakes import ScriptedChatModel


def tool_call(name: str, **args: Any) -> AIMessage:
    """A scripted model reply that asks to run one tool."""
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"call-{name}"}])


def delegate(subagent: str, task: str) -> AIMessage:
    """A scripted main-agent reply that hands `task` to a subagent."""
    return tool_call("task", description=task, subagent_type=subagent)


APPROVE = {"type": "approve"}


def invoke_approving(agent: Any, message: Any, context: Context, config: dict) -> dict:
    """Invoke the agent and approve every file change the tool gate asks about, as a student who says yes.

    Every write asks the student (agent/policy.py); tests about other layers approve, so the write goes ahead.
    """
    result = agent.invoke(message, context=context, config=config)
    while interrupts := result.get("__interrupt__"):
        resume = APPROVE if len(interrupts) == 1 else {i.id: APPROVE for i in interrupts}
        result = agent.invoke(Command(resume=resume), context=context, config=config)
    return result


def run(sandbox: Path, main: ScriptedChatModel, subagents: list, class_id: str = "designing-ai-agents",
        **kwargs: Any) -> dict:
    """One student turn through the main agent, with the given subagent specs. Every ask is approved."""
    agent = build_main_agent(main, sandbox, SEMESTER, subagents=subagents, **kwargs)
    context = Context(student_id="s1", class_id=class_id)
    return invoke_approving(agent, {"messages": [{"role": "user", "content": "help me study"}]}, context,
                            {"configurable": {"thread_id": thread_id_for(context, SEMESTER)}})


def last_tool_results(model: ScriptedChatModel) -> list[str]:
    """Tool results in the last request a fake model was sent."""
    return [m.text for m in model.calls[-1] if isinstance(m, ToolMessage)]


def task_results(result: dict) -> list[str]:
    """What the subagents returned to the main agent, in order."""
    return [m.text for m in result["messages"] if isinstance(m, ToolMessage) and m.name == "task"]


def files_in(sandbox: Path) -> dict[Path, str]:
    return {p: p.read_text() for p in sandbox.rglob("*") if p.is_file()}
