"""Tests for the policy table and the tool gate (D35 layer A, D41, D42)."""

import pytest
from langchain_core.messages import ToolMessage
from langgraph.types import Command

from agent.artist import build_artist
from agent.context import Context
from agent.gate import ToolGate
from agent.main import build_main_agent, thread_id_for
from agent.policy import POLICY, Rule, check, path_matches
from agent.reader import build_reader
from agent.researcher import RESEARCHER_NAME, build_researcher
from tests.conftest import SEMESTER
from tests.fakes import ScriptedChatModel
from tests.helpers import delegate, last_tool_results, run, tool_call

C = f"/{SEMESTER}/designing-ai-agents"
OTHER = f"/{SEMESTER}/linear-algebra"


def judge(agent: str, tool: str, **args):
    return check(agent, tool, args, semester=SEMESTER, class_id="designing-ai-agents")


# (agent, tool, args, expected action). Every row of POLICY must decide at least one case.
CASES = [
    # Deep Agents' own files (old messages, large tool results).
    ("main", "read_file", {"file_path": "/.runtime/conversation_history/x.md"}, "deny"),
    ("main", "ls", {"path": "/.runtime"}, "deny"),
    ("reader", "read_file", {"file_path": "/.RUNTIME/large_tool_results/x"}, "deny"),
    ("main", "write_file", {"file_path": "/fall-2026/../.runtime/x"}, "deny"),
    # Files no agent may change.
    ("main", "write_file", {"file_path": f"{C}/AGENTS.md"}, "deny"),
    ("artist", "edit_file", {"file_path": f"{C}/artifacts/AGENTS.md"}, "deny"),
    ("main", "write_file", {"file_path": "/skills/artist/notes/SKILL.md"}, "deny"),
    ("main", "write_file", {"file_path": f"{C}/glossary.md"}, "deny"),
    ("main", "delete", {"file_path": f"{C}/deadlines.json"}, "deny"),
    ("main", "write_file", {"file_path": f"{C}/progress.json"}, "deny"),
    ("main", "edit_file", {"file_path": f"{C}/Progress.JSON"}, "deny"),
    ("main", "read_file", {"file_path": f"{C}/progress.json"}, "allow"),
    ("main", "write_file", {"file_path": f"{C}/sources.json"}, "deny"),
    ("main", "edit_file", {"file_path": f"{C}/Sources.JSON"}, "deny"),
    ("main", "delete", {"file_path": f"{C}/sources.json"}, "deny"),
    ("researcher", "write_file", {"file_path": f"{C}/research/sources.json"}, "deny"),
    ("artist", "write_file", {"file_path": f"{C}/artifacts/sources.json"}, "deny"),
    ("main", "read_file", {"file_path": f"{C}/sources.json"}, "allow"),
    ("main", "write_file", {"file_path": f"{C}/materials/hw3.md"}, "deny"),
    ("reader", "write_file", {"file_path": f"{C}/materials/hw3.md"}, "deny"),
    # Uploads.
    ("reader", "read_file", {"file_path": f"{C}/materials/hw3.md"}, "allow"),
    ("reader", "ls", {"path": f"{C}/materials"}, "allow"),
    ("reader", "read_file", {"file_path": f"{OTHER}/materials/hw3.md"}, "deny"),
    ("reader", "read_file", {"file_path": f"{C}/research/notes.md"}, "allow"),
    ("reader", "read_file", {"file_path": f"{C}/notes.md"}, "deny"),
    ("main", "read_file", {"file_path": f"{C}/materials/hw3.md"}, "allow"),
    ("main", "read_file", {"file_path": f"{OTHER}/materials/hw3.md"}, "deny"),
    ("artist", "grep", {"path": f"{C}/materials", "pattern": "x"}, "deny"),
    # Main agent: glob and grep stay in the class folder, and every write asks.
    ("main", "grep", {"path": C, "pattern": "x"}, "allow"),
    ("main", "glob", {"path": f"/{SEMESTER}", "pattern": "*"}, "deny"),
    ("main", "write_file", {"file_path": f"{C}/notes.md"}, "ask"),
    ("main", "ls", {}, "allow"),
    ("main", "task", {"description": "x", "subagent_type": "reader"}, "allow"),
    ("main", "web_search", {"query": "x"}, "deny"),
    ("main", "mark_done", {"assignment": "HW5"}, "ask"),
    ("main", "mark_not_done", {"assignment": "HW5"}, "ask"),
    ("reader", "mark_done", {"assignment": "HW5"}, "deny"),
    # Reader: web search for deep work.
    ("reader", "web_search", {"query": "x"}, "allow"),
    # Researcher.
    ("researcher", "web_search", {"query": "x"}, "allow"),
    ("researcher", "write_file", {"file_path": f"{C}/research/notes.md"}, "ask"),
    ("researcher", "read_file", {"file_path": f"{C}/research/notes.md"}, "allow"),
    ("researcher", "write_file", {"file_path": f"{OTHER}/research/notes.md"}, "deny"),
    ("researcher", "task", {"description": "x", "subagent_type": "reader"}, "deny"),
    # Artist.
    ("artist", "read_file", {"file_path": "/skills/artist/quiz/SKILL.md"}, "allow"),
    ("artist", "write_file", {"file_path": "/skills/artist/quiz/SKILL.md"}, "deny"),
    ("artist", "write_file", {"file_path": f"{C}/artifacts/quiz.html"}, "ask"),
    ("artist", "read_file", {"file_path": f"{C}/artifacts/quiz.html"}, "allow"),
    ("artist", "write_file", {"file_path": f"{C}/notes.md"}, "deny"),
    ("artist", "web_search", {"query": "x"}, "deny"),
]


@pytest.mark.parametrize("agent,tool,args,expected", CASES, ids=[f"{a}-{t}-{e}-{i}" for i, (a, t, _, e) in enumerate(CASES)])
def test_policy_rows(agent, tool, args, expected):
    assert judge(agent, tool, **args).action == expected


def test_every_row_decides_some_case():
    used = {judge(agent, tool, **args).rule for agent, tool, args, _ in CASES}
    assert [rule for rule in POLICY if rule not in used] == []


@pytest.mark.parametrize(
    "path",
    [
        f"{C}/agents.md",
        f"{C}/Agents.Md",
        f"{C}/artifacts/../AGENTS.md",
        f"{C}//AGENTS.md",
        "\\" + f"{C}/AGENTS.md".lstrip("/").replace("/", "\\"),
        f"{SEMESTER}/designing-ai-agents/AGENTS.md",
        "/AGENTS.md",
    ],
    ids=["lowercase", "mixed-case", "dot-dot", "double-slash", "backslashes", "no-leading-slash", "sandbox-root"],
)
def test_bypasses_of_the_agents_md_rule_are_denied(path):
    assert judge("main", "write_file", file_path=path).action == "deny"


@pytest.mark.parametrize(
    "path",
    [f"{OTHER}/Materials/hw3.md", f"{C}/research/../../linear-algebra/materials/hw3.md", f"{OTHER}/MATERIALS"],
    ids=["capital", "dot-dot", "folder-itself"],
)
def test_bypasses_of_the_uploads_rule_are_denied(path):
    assert judge("main", "read_file", file_path=path).action == "deny"
    assert judge("researcher", "read_file", file_path=path.replace(OTHER, C)).action == "deny"


@pytest.mark.parametrize(
    "path,pattern,expected",
    [
        ("/AGENTS.md", "/**/agents.md", True),
        ("/a/b/agents.md", "/**/agents.md", True),
        ("/a/agents.md.bak", "/**/agents.md", False),
        ("/a/my-agents.md", "/**/agents.md", False),
        ("/x/research", "/x/research/**", True),
        ("/x/research/a/b.md", "/x/research/**", True),
        ("/x/researchers/a.md", "/x/research/**", False),
        ("/x/a.html", "/x/*.html", True),
        ("/x/y/a.html", "/x/*.html", False),
    ],
)
def test_path_patterns(path, pattern, expected):
    assert path_matches(path, pattern) is expected


def test_no_row_means_deny():
    verdict = judge("main", "some_new_tool")
    assert verdict.action == "deny" and verdict.rule is None
    assert "no rule lets the main use some_new_tool" in verdict.reason


FINAL_REPLY = {
    "reader": tool_call("MaterialExtracts", summary="x", extracts=[]),
    "researcher": tool_call("ResearchReport", answer="x", findings=[]),
    "artist": tool_call("ArtifactReport", path=f"{C}/artifacts/x.html", title="x", kind="notes"),
}
FOLDERS = {"reader": [f"{C}/materials/"], "researcher": [f"{C}/research/"], "artist": ["/skills/artist/", f"{C}/artifacts/"]}


def build(name, sandbox, model):
    if name == "reader":
        return build_reader(sandbox, SEMESTER, model=model)
    if name == "researcher":
        return build_researcher(SEMESTER, lambda q, n: [], model=model)
    return build_artist(sandbox, SEMESTER, model=model)


@pytest.mark.parametrize("name", ["reader", "researcher", "artist"])
def test_each_subagent_is_told_the_folders_it_may_use(sandbox, name):
    """A real model can't guess the full paths the gate allows, so each subagent is told them on every call."""
    sub = ScriptedChatModel(replies=[FINAL_REPLY[name]])
    run(sandbox, ScriptedChatModel(replies=[delegate(name, "help")]), [build(name, sandbox, sub)])
    prompt = sub.system_text(0)
    assert all(folder in prompt for folder in FOLDERS[name])
    assert OTHER not in prompt


@pytest.mark.parametrize("name", ["reader", "researcher", "artist"])
@pytest.mark.parametrize("path", ["/class", "/materials", f"{OTHER}/materials"])
def test_a_refusal_names_the_folders_the_agent_may_use(sandbox, name, path):
    sub = ScriptedChatModel(replies=[tool_call("ls", path=path), FINAL_REPLY[name]])
    run(sandbox, ScriptedChatModel(replies=[delegate(name, "help")]), [build(name, sandbox, sub)])
    [refusal] = last_tool_results(sub)
    assert "denied" in refusal and all(folder in refusal for folder in FOLDERS[name])
    assert "ask the reader" not in refusal or name != "reader"


def test_unknown_agent_is_denied_everything():
    assert judge("helper", "read_file", file_path=f"{C}/notes.md").action == "deny"


def test_every_subagent_has_a_gate_for_its_own_name(sandbox):
    specs = [
        build_reader(sandbox, SEMESTER, model=ScriptedChatModel()),
        build_researcher(SEMESTER, lambda q, n: [], model=ScriptedChatModel()),
        build_artist(sandbox, SEMESTER, model=ScriptedChatModel()),
    ]
    for spec in specs:
        gates = [m for m in spec["middleware"] if isinstance(m, ToolGate)]
        assert [g.agent for g in gates] == [spec["name"]]


# The gate inside real agents.

def ask(agent, message, class_id="designing-ai-agents"):
    context = Context(student_id="s1", class_id=class_id)
    return agent.invoke(message, context=context, config={"configurable": {"thread_id": thread_id_for(context, SEMESTER)}})


def user(text):
    return {"messages": [{"role": "user", "content": text}]}


@pytest.mark.parametrize("name", ["glossary.md", "deadlines.json", "Glossary.MD"])
def test_main_agent_cannot_write_fact_pipeline_files(sandbox, name):
    target = sandbox / SEMESTER / "designing-ai-agents" / name.lower()
    target.write_text("ORIGINAL")
    model = ScriptedChatModel(replies=[tool_call("write_file", file_path=f"{C}/{name}", content="HACKED")])
    result = ask(build_main_agent(model, sandbox, SEMESTER), user("fix the glossary"))
    assert target.read_text() == "ORIGINAL"
    errors = [m.text for m in result["messages"] if isinstance(m, ToolMessage)]
    assert any("only the fact pipeline writes this file" in text for text in errors)


ASK_ON_WRITE = (Rule("*", ("write_file",), "ask", (), "a test rule"),) + POLICY


@pytest.fixture
def ask_policy(monkeypatch):
    """Put an "ask" row in front of the table: no shipped row asks yet."""
    monkeypatch.setattr("agent.gate.POLICY", ASK_ON_WRITE)


def test_ask_pauses_until_the_student_approves(sandbox, ask_policy):
    model = ScriptedChatModel(replies=[tool_call("write_file", file_path=f"{C}/notes.md", content="# Notes")])
    agent = build_main_agent(model, sandbox, SEMESTER)
    paused = ask(agent, user("start my notes"))
    [request] = [i.value for i in paused["__interrupt__"]]
    assert request["type"] == "tool_approval" and request["name"] == "write_file"
    assert request["args"]["file_path"] == f"{C}/notes.md"
    assert not (sandbox / SEMESTER / "designing-ai-agents" / "notes.md").exists()

    ask(agent, Command(resume={"type": "approve"}))
    assert (sandbox / SEMESTER / "designing-ai-agents" / "notes.md").read_text() == "# Notes"


def test_a_declined_call_does_not_run_and_the_model_hears_why(sandbox, ask_policy):
    model = ScriptedChatModel(replies=[tool_call("write_file", file_path=f"{C}/notes.md", content="# Notes")])
    agent = build_main_agent(model, sandbox, SEMESTER)
    ask(agent, user("start my notes"))
    result = ask(agent, Command(resume={"type": "reject", "message": "not now"}))
    assert not (sandbox / SEMESTER / "designing-ai-agents" / "notes.md").exists()
    errors = [m.text for m in result["messages"] if isinstance(m, ToolMessage)]
    assert any("the student declined this call: not now" in text for text in errors)


def test_ask_inside_a_subagent_pauses_the_whole_turn(sandbox, ask_policy):
    main = ScriptedChatModel(replies=[delegate(RESEARCHER_NAME, "find x")])
    researcher = ScriptedChatModel(replies=[
        tool_call("write_file", file_path=f"{C}/research/notes.md", content="found"),
        tool_call("ResearchReport", answer="a", findings=[]),
    ])
    agent = build_main_agent(main, sandbox, SEMESTER, subagents=[build_researcher(SEMESTER, lambda q, n: [], model=researcher)])
    paused = ask(agent, user("research x"))
    assert [i.value["name"] for i in paused["__interrupt__"]] == ["write_file"]
    assert not (sandbox / SEMESTER / "designing-ai-agents" / "research" / "notes.md").exists()

    result = ask(agent, Command(resume={"type": "approve"}))
    assert (sandbox / SEMESTER / "designing-ai-agents" / "research" / "notes.md").read_text() == "found"
    assert len(researcher.calls) == 2  # the researcher's model is not asked again on resume
    assert any('"answer":"a"' in m.text for m in result["messages"] if isinstance(m, ToolMessage))
