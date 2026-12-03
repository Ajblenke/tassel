"""Tests for the SQLite checkpointer (D43): class chats survive closing and reopening the app."""

from pathlib import Path

import pytest

from agent.context import Context
from agent.main import build_main_agent, thread_id_for
from agent.reader import READER_NAME, build_reader
from agent.storage import BUSY_TIMEOUT_SECONDS, open_checkpointer
from tests.conftest import SEMESTER
from tests.fakes import ScriptedChatModel
from tests.helpers import delegate, tool_call


def ask(agent, text: str, class_id: str = "designing-ai-agents"):
    context = Context(student_id="s1", class_id=class_id)
    return agent.invoke(
        {"messages": [{"role": "user", "content": text}]},
        context=context,
        config={"configurable": {"thread_id": thread_id_for(context, SEMESTER)}},
    )


def session(sandbox: Path, db: Path, *turns: tuple[str, str]) -> ScriptedChatModel:
    """Open the database, build a fresh agent, send (class_id, text) turns, then close everything."""
    model = ScriptedChatModel()
    with open_checkpointer(db, sandbox) as checkpointer:
        agent = build_main_agent(model, sandbox, SEMESTER, checkpointer=checkpointer)
        for class_id, text in turns:
            ask(agent, text, class_id=class_id)
    return model


@pytest.fixture
def db(tmp_path_factory) -> Path:
    # A separate folder from the sandbox, as in a real install.
    return tmp_path_factory.mktemp("state") / "assistant.sqlite"


def test_class_chat_survives_rebuilding_the_agent(sandbox, db):
    session(sandbox, db, ("designing-ai-agents", "my project partner is Joseph"))
    model = session(sandbox, db, ("designing-ai-agents", "who is my partner?"))
    sent = [m.text for m in model.calls[0]]
    assert "my project partner is Joseph" in sent
    assert sent[-1] == "who is my partner?"


def test_classes_stay_separate_after_reopening(sandbox, db):
    session(sandbox, db, ("designing-ai-agents", "agents question"), ("linear-algebra", "matrix question"))
    model = session(sandbox, db, ("linear-algebra", "next question"))
    sent = [m.text for m in model.calls[0]]
    assert "matrix question" in sent
    assert "agents question" not in sent
    # The persona still comes from the class file, not from the saved thread.
    assert "linear algebra tutor" in sent[0] and "agents tutor" not in sent[0]


def test_new_file_starts_with_no_history(sandbox, db):
    model = session(sandbox, db, ("designing-ai-agents", "hello"))
    assert [m.text for m in model.calls[0][1:]] == ["hello"]
    assert db.is_file()


@pytest.mark.parametrize("inside", ["assistant.sqlite", f"{SEMESTER}/assistant.sqlite", f"{SEMESTER}/../x.sqlite"])
def test_database_inside_the_sandbox_is_refused(sandbox, inside):
    with pytest.raises(ValueError, match="inside the sandbox"):
        with open_checkpointer(sandbox / inside, sandbox):
            pass
    assert not (sandbox / inside).exists()


def test_symlink_into_the_sandbox_is_refused(sandbox, tmp_path_factory):
    link = tmp_path_factory.mktemp("state") / "assistant.sqlite"
    link.symlink_to(sandbox / "assistant.sqlite")
    with pytest.raises(ValueError, match="inside the sandbox"):
        with open_checkpointer(link, sandbox):
            pass


def test_subagent_results_survive_reopening(sandbox, db):
    # Subagent replies are structured (MaterialExtracts); they must save and load cleanly too.
    materials = sandbox / SEMESTER / "designing-ai-agents" / "materials"
    materials.mkdir()
    (materials / "hw3.md").write_text("Homework 3 covers ReAct.")
    extracts = tool_call(
        "MaterialExtracts",
        summary="Homework 3 covers ReAct.",
        extracts=[{"kind": "concept", "text": "ReAct mixes reasoning and tool calls.",
                   "source_file": f"/{SEMESTER}/designing-ai-agents/materials/hw3.md"}],
    )
    main = ScriptedChatModel(replies=[delegate(READER_NAME, "What does hw3 cover?")])
    reader = build_reader(sandbox, SEMESTER, model=ScriptedChatModel(replies=[extracts]))
    with open_checkpointer(db, sandbox) as checkpointer:
        agent = build_main_agent(main, sandbox, SEMESTER, subagents=[reader], checkpointer=checkpointer)
        ask(agent, "help me with hw3")

    model = session(sandbox, db, ("designing-ai-agents", "thanks"))
    assert any("ReAct mixes reasoning and tool calls." in m.text for m in model.calls[0])


def test_a_save_waits_for_another_writer(sandbox, db):
    # Intake shares the file (D43); a chat save must wait for its lock, not fail after 5 seconds.
    with open_checkpointer(db, sandbox) as checkpointer:
        assert checkpointer.conn.execute("PRAGMA busy_timeout").fetchone()[0] == BUSY_TIMEOUT_SECONDS * 1000
