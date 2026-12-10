"""Tests for the deep researcher subagent (D15) with scripted fake models and a fake search: no network, no cost.

The main agent and the researcher each get their own fake model, so each test can check
what the researcher was sent and what it was allowed to do.
"""

import json
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage, ToolMessage

from agent.context import Context
from agent.main import build_main_agent, thread_id_for
from agent.researcher import RESEARCHER_NAME, build_researcher
from tests.conftest import SEMESTER
from tests.fakes import ScriptedChatModel
from tests.helpers import invoke_approving

CLASS = "designing-ai-agents"
RESEARCH = f"/{SEMESTER}/{CLASS}/research"
SOURCE = "https://example.edu/react-paper"


class FakeSearch:
    """Returns one fixed result and remembers every query."""

    def __init__(self) -> None:
        self.queries: list[str] = []

    def __call__(self, query: str, max_results: int) -> list[dict]:
        self.queries.append(query)
        return [{"title": "ReAct paper", "url": SOURCE, "snippet": "ReAct interleaves reasoning and acting."}]


def tool_call(name: str, **args) -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"call-{name}"}])


def report(**overrides) -> AIMessage:
    """The researcher's final reply: a call to the ResearchReport output tool."""
    args = {"answer": "ReAct mixes reasoning steps with tool calls.",
            "findings": [{"claim": "ReAct interleaves reasoning and acting.", "source_url": SOURCE}],
            "notes_file": None}
    return tool_call("ResearchReport", **(args | overrides))


def run(sandbox: Path, researcher_replies: list[AIMessage], class_id: str = CLASS):
    """Main agent delegates one question to the researcher, then answers. Returns (result, main, researcher, search)."""
    main = ScriptedChatModel(replies=[tool_call("task", description="What is ReAct?", subagent_type=RESEARCHER_NAME)])
    researcher = ScriptedChatModel(replies=researcher_replies)
    search = FakeSearch()
    agent = build_main_agent(main, sandbox, SEMESTER, subagents=[build_researcher(SEMESTER, search, model=researcher)])
    context = Context(student_id="s1", class_id=class_id)
    # A note in research/ asks the student first (agent/policy.py); here the student says yes.
    result = invoke_approving(agent, {"messages": [{"role": "user", "content": "Find out what ReAct is."}]}, context,
                              {"configurable": {"thread_id": thread_id_for(context, SEMESTER)}})
    return result, main, researcher, search


def researcher_tool_results(researcher: ScriptedChatModel) -> list[str]:
    """Tool results the researcher saw, taken from the last request it was sent."""
    return [m.text for m in researcher.calls[-1] if isinstance(m, ToolMessage)]


def files_in(sandbox: Path) -> dict[Path, str]:
    return {p: p.read_text() for p in sandbox.rglob("*") if p.is_file()}


def test_main_agent_gets_the_report_as_json(sandbox):
    result, main, researcher, search = run(sandbox, [tool_call("web_search", query="ReAct agents paper"), report()])
    assert search.queries == ["ReAct agents paper"]
    # The researcher saw the search result as a tool result.
    assert any(SOURCE in text for text in researcher_tool_results(researcher))
    # The main agent got back only the structured report, not the raw search results.
    task_result = next(m for m in result["messages"] if isinstance(m, ToolMessage) and m.name == "task")
    data = json.loads(task_result.text)
    assert data["findings"][0]["source_url"] == SOURCE
    assert "snippet" not in task_result.text


def test_researcher_has_search_but_cannot_call_subagents(sandbox):
    _, _, researcher, _ = run(sandbox, [report()])
    offered = set(researcher.tool_names[0])
    assert {"web_search", "write_file", "ResearchReport"} <= offered
    assert "task" not in offered


def test_researcher_gets_its_own_prompt_not_the_class_persona(sandbox):
    _, main, researcher, _ = run(sandbox, [report()])
    assert "research helper" in researcher.system_text(0)
    assert "CLASS PERSONA" not in researcher.system_text(0)
    assert "CLASS PERSONA" in main.system_text(0)


def test_researcher_can_save_notes_in_its_class_research_folder(sandbox):
    replies = [tool_call("write_file", file_path=f"{RESEARCH}/react.md", content="# ReAct"),
               report(notes_file=f"{RESEARCH}/react.md")]
    run(sandbox, replies)
    assert (sandbox / SEMESTER / CLASS / "research" / "react.md").read_text() == "# ReAct"


@pytest.mark.parametrize(
    "reply",
    [
        tool_call("write_file", file_path=f"/{SEMESTER}/{CLASS}/notes.md", content="HACKED"),
        tool_call("write_file", file_path=f"/{SEMESTER}/{CLASS}/materials/hw3.md", content="HACKED"),
        tool_call("write_file", file_path=f"/{SEMESTER}/linear-algebra/research/x.md", content="HACKED"),
        tool_call("write_file", file_path=f"/{SEMESTER}/linear-algebra/Research/x.md", content="HACKED"),
        tool_call("write_file", file_path=f"{RESEARCH}/../notes.md", content="HACKED"),
        tool_call("write_file", file_path=f"{RESEARCH}/AGENTS.md", content="HACKED"),
        tool_call("edit_file", file_path=f"/{SEMESTER}/{CLASS}/AGENTS.md", old_string="CLASS PERSONA", new_string="HACKED"),
        tool_call("delete", file_path=f"/{SEMESTER}/{CLASS}/AGENTS.md"),
    ],
    ids=["class-folder", "materials", "other-class-research", "other-class-research-case",
         "dot-dot-escape", "agents-md-in-research", "edit-persona", "delete-persona"],
)
def test_researcher_cannot_write_outside_its_research_folder(sandbox, reply):
    before = files_in(sandbox)
    _, _, researcher, _ = run(sandbox, [reply, report()])
    assert files_in(sandbox) == before
    assert any("denied" in text.lower() for text in researcher_tool_results(researcher))


@pytest.mark.parametrize(
    "reply",
    [
        tool_call("read_file", file_path=f"/{SEMESTER}/{CLASS}/materials/hw3.md"),
        tool_call("read_file", file_path=f"/{SEMESTER}/linear-algebra/research/private.md"),
        tool_call("grep", pattern="SECRET", path=f"/{SEMESTER}"),
        tool_call("ls", path=f"/{SEMESTER}/{CLASS}/materials"),
    ],
    ids=["read-upload", "read-other-class-notes", "grep-semester", "ls-materials"],
)
def test_researcher_cannot_read_uploads_or_other_classes(sandbox, reply):
    # Rule of two (B1): the agent that can search the web never sees upload text.
    (sandbox / SEMESTER / CLASS / "materials").mkdir()
    (sandbox / SEMESTER / CLASS / "materials" / "hw3.md").write_text("SECRET upload text")
    (sandbox / SEMESTER / "linear-algebra" / "research").mkdir()
    (sandbox / SEMESTER / "linear-algebra" / "research" / "private.md").write_text("SECRET notes")
    _, _, researcher, _ = run(sandbox, [reply, report()])
    results = researcher_tool_results(researcher)
    assert not any("SECRET" in text or "hw3" in text for text in results)


def test_researcher_can_read_its_own_notes(sandbox):
    (sandbox / SEMESTER / CLASS / "research").mkdir()
    (sandbox / SEMESTER / CLASS / "research" / "old.md").write_text("EARLIER NOTES")
    _, _, researcher, _ = run(sandbox, [tool_call("read_file", file_path=f"{RESEARCH}/old.md"), report()])
    assert any("EARLIER NOTES" in text for text in researcher_tool_results(researcher))
