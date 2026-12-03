"""Tests for the terminal chat's helpers (agent/chat.py)."""

import os

from agent.chat import saved_files, snapshot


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
