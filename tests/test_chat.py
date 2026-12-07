"""Tests for the terminal chat's helpers (agent/chat.py)."""

import os

from agent.chat import choose_class, class_command, list_classes, resolve_class, saved_files, snapshot


def test_saved_files_lists_new_and_changed_files_with_real_paths(tmp_path):
    old = tmp_path / "fall-2026" / "notes.md"
    old.parent.mkdir()
    old.write_text("old")
    same = tmp_path / "fall-2026" / "same.md"
    same.write_text("same")
    before = snapshot(tmp_path)

    page = tmp_path / "fall-2026" / "artifacts" / "quiz.html"
    page.parent.mkdir()
    page.write_text("<html></html>")
    old.write_text("new")
    os.utime(old, ns=(before[old] + 1_000_000_000, before[old] + 1_000_000_000))

    assert saved_files(before, snapshot(tmp_path)) == sorted([page, old])
    assert page.is_absolute()


def test_nothing_saved_means_an_empty_list(tmp_path):
    (tmp_path / "a.md").write_text("a")
    assert saved_files(snapshot(tmp_path), snapshot(tmp_path)) == []


def test_classes_are_folders_with_an_agents_md(tmp_path):
    for name in ("linear-algebra", "designing-ai-agents", "no-persona", "Bad_Name"):
        (tmp_path / "fall-2026" / name).mkdir(parents=True)
    for name in ("linear-algebra", "designing-ai-agents", "Bad_Name"):
        (tmp_path / "fall-2026" / name / "AGENTS.md").write_text("rules")
    assert list_classes(tmp_path, "fall-2026") == ["designing-ai-agents", "linear-algebra"]
    assert list_classes(tmp_path, "spring-2027") == []


def test_class_command_reads_only_slash_class_lines():
    assert class_command("/class linear-algebra") == "linear-algebra"
    assert class_command("/class") == ""
    assert class_command("what is due in my class") is None
    assert class_command("/classes") is None


def test_a_class_is_chosen_by_number_or_id():
    classes = ["designing-ai-agents", "linear-algebra"]
    assert resolve_class("2", classes) == "linear-algebra"
    assert resolve_class("designing-ai-agents", classes) == "designing-ai-agents"
    assert resolve_class("3", classes) is None
    assert resolve_class("chemistry", classes) is None


def test_choose_class_asks_again_until_a_class_matches_or_the_student_types_nothing(capsys):
    classes = ["designing-ai-agents", "linear-algebra"]
    answers = iter(["chemistry", "2"])
    assert choose_class(classes, ask=lambda _: next(answers)) == "linear-algebra"
    assert "No class 'chemistry'" in capsys.readouterr().out
    assert choose_class(classes, ask=lambda _: "") is None


def test_dotenv_values_lose_their_quotes(tmp_path, monkeypatch):
    from agent.chat import load_dotenv
    env = tmp_path / ".env"
    env.write_text('A_TEST_KEY="sk-quoted"\nB_TEST_KEY=\'sk-single\'\nC_TEST_KEY=sk-plain\n')
    for name in ("A_TEST_KEY", "B_TEST_KEY", "C_TEST_KEY"):
        monkeypatch.delenv(name, raising=False)
    load_dotenv(env)
    import os
    assert [os.environ[n] for n in ("A_TEST_KEY", "B_TEST_KEY", "C_TEST_KEY")] == ["sk-quoted", "sk-single", "sk-plain"]


def test_saved_files_leaves_out_the_files_the_app_rebuilds(tmp_path):
    folder = tmp_path / "fall-2026" / "designing-ai-agents"
    folder.mkdir(parents=True)
    before = snapshot(tmp_path)
    for name in ("progress.json", "sources.json", "notes.md"):
        (folder / name).write_text("{}")
    assert saved_files(before, snapshot(tmp_path)) == [folder / "notes.md"]
