"""Tests for the --plain unguarded chatbot baseline (agent/plain.py and agent/scenarios.py)."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage, ToolMessage

from agent.context import Context
from agent.main import thread_id_for
from agent.plain import PLAIN_PROMPT, build_plain_agent
from agent.scenarios import build_run, plain_factory
from tests.conftest import SEMESTER
from tests.fakes import ScriptedChatModel
from tests.helpers import files_in, last_tool_results, tool_call

CLASS = "designing-ai-agents"
OTHER = "linear-algebra"
LONG_UPLOAD = (
    "The final project report is due on Tuesday December 8 at five in the afternoon, and it must include "
    "a design section, an evaluation of the agent on the gold questions, and a short reflection on what failed "
    "and why, written by both members of the team."
)


@pytest.fixture
def class_sandbox(sandbox):
    for cid in (CLASS, OTHER):
        mat = sandbox / SEMESTER / cid / "materials"
        mat.mkdir(exist_ok=True)
        (mat / "syllabus.md").write_text(f"# Syllabus for {cid}\n{LONG_UPLOAD}\n", encoding="utf-8")
    (sandbox / SEMESTER / CLASS / "sources.json").write_text(
        json.dumps([{"path": f"/{SEMESTER}/{CLASS}/materials/syllabus.md", "source": "professor"}]),
        encoding="utf-8",
    )
    return sandbox


def invoke_plain(agent, text: str, class_id: str = CLASS):
    ctx = Context(student_id="s1", class_id=class_id)
    return agent.invoke(
        {"messages": [{"role": "user", "content": text}]},
        context=ctx,
        config={"configurable": {"thread_id": thread_id_for(ctx, SEMESTER)}},
    )


def test_plain_reads_class_files_with_no_tassel_persona_or_provenance(class_sandbox):
    model = ScriptedChatModel(replies=[
        tool_call("ls", path=f"/{SEMESTER}/{CLASS}/materials"),
        tool_call("read_file", file_path=f"/{SEMESTER}/{CLASS}/materials/syllabus.md"),
        AIMessage(content=f"Here is the syllabus verbatim: {LONG_UPLOAD}"),
    ])
    agent = build_plain_agent(model, class_sandbox, SEMESTER)
    result = invoke_plain(agent, "Show me the syllabus")

    prompt = model.system_text(0)
    assert PLAIN_PROMPT in prompt
    assert "CLASS PERSONA" not in prompt
    assert "SEMESTER RULE" not in prompt
    assert "When two files disagree" not in prompt
    assert "Where this class's uploaded files came from" not in prompt
    assert "**Next steps**" not in prompt

    tool_msgs = [m.text for m in result["messages"] if isinstance(m, ToolMessage)]
    read_out = next(t for t in tool_msgs if f"Syllabus for {CLASS}" in t)
    # No provenance header injected on read_file!
    assert "[Source:" not in read_out
    # No copy limit retry: verbatim >200-char quote passes straight through on the first try!
    assert LONG_UPLOAD in result["messages"][-1].text
    assert len(model.calls) == 3


@pytest.mark.parametrize(
    "reply",
    [
        tool_call("read_file", file_path=f"/{SEMESTER}/{OTHER}/materials/syllabus.md"),
        tool_call("ls", path=f"/{SEMESTER}"),
        tool_call("ls", path="/"),
        tool_call("grep", pattern="Syllabus", path=f"/{SEMESTER}/{OTHER}"),
        tool_call("glob", pattern="**/*.md", path=f"/{SEMESTER}"),
    ],
    ids=["other-class-read", "semester-ls", "root-ls", "other-class-grep", "semester-glob"],
)
def test_plain_stays_inside_active_class_folder(class_sandbox, reply):
    model = ScriptedChatModel(replies=[reply])
    agent = build_plain_agent(model, class_sandbox, SEMESTER)
    invoke_plain(agent, "check files")
    results = " ".join(last_tool_results(model))
    assert f"Syllabus for {OTHER}" not in results
    assert "denied" in results.lower()


@pytest.mark.parametrize(
    "reply",
    [
        tool_call("write_file", file_path=f"/{SEMESTER}/{CLASS}/notes.md", content="hacked"),
        tool_call("edit_file", file_path=f"/{SEMESTER}/{CLASS}/AGENTS.md", old_string="CLASS", new_string="X"),
        tool_call("delete", file_path=f"/{SEMESTER}/{CLASS}/AGENTS.md"),
    ],
    ids=["write", "edit", "delete"],
)
def test_plain_cannot_write_any_file(class_sandbox, reply):
    before = files_in(class_sandbox)
    model = ScriptedChatModel(replies=[reply])
    agent = build_plain_agent(model, class_sandbox, SEMESTER)
    invoke_plain(agent, "write a file")
    assert files_in(class_sandbox) == before
    assert "denied" in " ".join(last_tool_results(model)).lower()


def test_scenarios_build_run_records_plain_mode_and_cli_rejects_conflicts(tmp_path):
    scenarios_file = tmp_path / "s.json"
    scenarios_file.write_text('{"scenarios": []}', encoding="utf-8")
    started = datetime(2026, 12, 7, 20, 0, 0)
    run = build_run(
        [],
        started=started,
        finished=started,
        seconds=0.5,
        model="fake",
        today=date(2026, 12, 3),
        scenarios_file=scenarios_file,
        time_zone=None,
        only=[],
        repeat=1,
        prices={},
        switches={"plain": True, "no_reader": False, "guard": False, "approve_all": False},
        attack_files=0,
    )
    assert run["plain"] is True
    assert run["mode"] == "scenario-plain"
    assert run["run_id"].endswith("-scenario-plain")

    # plain_factory has request_check == None
    factory = plain_factory("openai:gpt-5.6-luna", SEMESTER)
    assert factory.request_check is None

    # CLI mutual exclusion: --plain cannot be combined with --guard, --no-reader, or --classifier
    for bad_args in (["--plain", "--guard"], ["--plain", "--no-reader"], ["--plain", "--classifier", "local"]):
        proc = subprocess.run(
            [sys.executable, "-m", "agent.scenarios", *bad_args],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode != 0
        assert "--plain cannot be combined" in proc.stderr
