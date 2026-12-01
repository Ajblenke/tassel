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
    # write_file isn't offered; if the model calls it anyway, the folder guard refuses it first.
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
