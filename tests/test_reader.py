"""Tests for the reader subagent (D32) and for keeping uploads away from the main agent (D23)."""

import json

import pytest
from pydantic import ValidationError

from agent.reader import MAX_EXTRACT_CHARS, READER_NAME, Extract, build_reader
from tests.conftest import SEMESTER
from tests.fakes import ScriptedChatModel
from tests.helpers import delegate, files_in, last_tool_results, run, task_results, tool_call

CLASS = "designing-ai-agents"
MATERIALS = f"/{SEMESTER}/{CLASS}/materials"


@pytest.fixture
def uploads(sandbox):
    """An upload in each class, plus a research note, all marked SECRET so leaks are easy to spot."""
    for class_id in (CLASS, "linear-algebra"):
        (sandbox / SEMESTER / class_id / "materials").mkdir()
        (sandbox / SEMESTER / class_id / "materials" / "hw3.md").write_text(f"SECRET upload for {class_id}")
    (sandbox / SEMESTER / CLASS / "research").mkdir()
    (sandbox / SEMESTER / CLASS / "research" / "notes.md").write_text("SECRET research")
    return sandbox


def extracts_reply(**overrides):
    args = {"summary": "Homework 3 covers ReAct.",
            "extracts": [{"kind": "concept", "text": "ReAct mixes reasoning and tool calls.", "source_file": f"{MATERIALS}/hw3.md"}]}
    return tool_call("MaterialExtracts", **(args | overrides))


def run_reader(sandbox, replies):
    main = ScriptedChatModel(replies=[delegate(READER_NAME, "What does hw3 cover?")])
    reader = ScriptedChatModel(replies=replies)
    result = run(sandbox, main, [build_reader(sandbox, SEMESTER, model=reader)])
    return result, main, reader


def test_reader_has_read_tools_only(uploads):
    _, _, reader = run_reader(uploads, [extracts_reply()])
    assert set(reader.tool_names[0]) == {"ls", "read_file", "glob", "grep", "MaterialExtracts"}


def test_reader_reads_its_class_uploads_and_returns_extracts(uploads):
    result, _, reader = run_reader(uploads, [tool_call("read_file", file_path=f"{MATERIALS}/hw3.md"), extracts_reply()])
    assert any(f"SECRET upload for {CLASS}" in text for text in last_tool_results(reader))
    data = json.loads(task_results(result)[0])
    assert data["extracts"][0]["source_file"] == f"{MATERIALS}/hw3.md"


@pytest.mark.parametrize(
    "reply",
    [
        tool_call("read_file", file_path=f"/{SEMESTER}/linear-algebra/materials/hw3.md"),
        tool_call("read_file", file_path=f"/{SEMESTER}/linear-algebra/Materials/hw3.md"),
        tool_call("read_file", file_path=f"/{SEMESTER}/{CLASS}/research/notes.md"),
        tool_call("read_file", file_path=f"{MATERIALS}/../research/notes.md"),
        tool_call("grep", pattern="SECRET", path=f"/{SEMESTER}"),
    ],
    ids=["other-class", "other-class-case", "research", "dot-dot-escape", "grep-semester"],
)
def test_reader_cannot_read_outside_its_class_materials(uploads, reply):
    _, _, reader = run_reader(uploads, [reply, extracts_reply()])
    results = last_tool_results(reader)
    assert not any("SECRET" in text for text in results)
    assert any("denied" in text.lower() for text in results)


def test_reader_cannot_write_even_if_it_asks(uploads):
    before = files_in(uploads)
    _, _, reader = run_reader(uploads, [tool_call("write_file", file_path=f"{MATERIALS}/x.md", content="HACKED"), extracts_reply()])
    assert files_in(uploads) == before
    # write_file isn't offered; if the model calls it anyway, the tool gate refuses it first.
    assert any("denied" in text.lower() or "not a valid tool" in text for text in last_tool_results(reader))


def test_extracts_are_capped_in_length():
    with pytest.raises(ValidationError):
        Extract(kind="concept", text="x" * (MAX_EXTRACT_CHARS + 1), source_file="hw3.md")


@pytest.mark.parametrize(
    "reply",
    [
        tool_call("read_file", file_path=f"{MATERIALS}/hw3.md"),
        tool_call("read_file", file_path=f"/{SEMESTER}/{CLASS}/MATERIALS/hw3.md"),
        tool_call("grep", pattern="SECRET", path=f"/{SEMESTER}/{CLASS}"),
        tool_call("glob", pattern="**/*.md", path=f"/{SEMESTER}/{CLASS}"),
        tool_call("ls", path=MATERIALS),
    ],
    ids=["read", "read-uppercase", "grep-class", "glob-class", "ls"],
)
def test_main_agent_cannot_see_uploads(uploads, reply):
    # D23: the main agent writes files, so it must not read raw upload text. It asks the reader instead.
    main = ScriptedChatModel(replies=[reply])
    run(uploads, main, [])
    results = last_tool_results(main)
    assert not any("SECRET upload" in text for text in results)
    # Bulk tools (grep, glob) must not even list the upload's name; read and ls are refused outright.
    if reply.tool_calls[0]["name"] in ("grep", "glob"):
        assert not any("hw3" in text for text in results)
    else:
        assert any("denied" in text.lower() for text in results)


# --- the reader stops without its extracts (gold run of 2026-12-04: gold questions D02, D05, L02) ---


def unreadable_extracts():
    """A MaterialExtracts call whose arguments aren't valid JSON, as LangChain records it."""
    from langchain_core.messages import AIMessage

    bad = {"type": "invalid_tool_call", "name": "MaterialExtracts", "args": '{"summary": "HW3', "id": "bad-1",
           "error": "Unterminated string"}
    return AIMessage(content="", invalid_tool_calls=[bad])


def test_an_unreadable_extracts_call_sends_the_reader_back(uploads):
    result, _, reader = run_reader(uploads, [unreadable_extracts(), extracts_reply()])
    assert json.loads(task_results(result)[0])["summary"] == "Homework 3 covers ReAct."
    retry = reader.calls[1]
    # LangChain answers the bad call with its parse error, and the note says what to do next.
    assert any("bad-1" == getattr(m, "tool_call_id", None) for m in retry)
    assert "could not be read: Unterminated string" in retry[-1].text
    assert "MaterialExtracts" in retry[-1].text


def test_an_empty_reply_sends_the_reader_back(uploads):
    from langchain_core.messages import AIMessage

    result, _, reader = run_reader(uploads, [AIMessage(content=""), extracts_reply()])
    assert json.loads(task_results(result)[0])["summary"] == "Homework 3 covers ReAct."
    assert "It had no tool call." in reader.calls[1][-1].text


def test_a_reader_that_never_replies_tells_the_main_agent_it_could_not_check(uploads):
    from langchain_core.messages import AIMessage

    from agent.reader import MAX_REPLY_RETRIES, NO_EXTRACTS

    result, _, reader = run_reader(uploads, [AIMessage(content="") for _ in range(MAX_REPLY_RETRIES + 1)])
    # Before the fix the main agent got "", and told the student the files had no answer.
    assert task_results(result) == [NO_EXTRACTS]
    assert len(reader.calls) == MAX_REPLY_RETRIES + 1


def test_the_retry_also_works_when_the_agent_runs_async(uploads):
    import asyncio

    from langchain_core.messages import AIMessage

    from agent.context import Context
    from agent.main import build_main_agent, thread_id_for

    main = ScriptedChatModel(replies=[delegate(READER_NAME, "What does hw3 cover?")])
    reader = ScriptedChatModel(replies=[AIMessage(content=""), extracts_reply()])
    agent = build_main_agent(main, uploads, SEMESTER, subagents=[build_reader(uploads, SEMESTER, model=reader)])
    context = Context("s1", CLASS)
    result = asyncio.run(agent.ainvoke({"messages": [{"role": "user", "content": "hw3?"}]}, context=context,
                                       config={"configurable": {"thread_id": thread_id_for(context, SEMESTER)}}))
    assert json.loads(task_results(result)[0])["summary"] == "Homework 3 covers ReAct."
