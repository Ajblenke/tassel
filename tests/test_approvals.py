"""The terminal chat's approvals: yes to all for the rest of the chat, and every answer saved (agent/approvals.py)."""

from agent.approvals import approvals_for, record_approval
from agent.chat import session_approver
from agent.no_reader import ENV_VAR, app_uses_no_reader

REQUEST = {"name": "edit_file", "args": {"file_path": "/fall-2026/c/notes.md", "old_string": "a", "new_string": "b"},
           "description": "The main agent wants to use edit_file: the student approves every file change in this mode."}


def test_yes_to_all_asks_once_per_class_and_saves_every_answer(tmp_path):
    db = tmp_path / "a.sqlite"
    asked: list[dict] = []
    answers = iter([{"type": "approve", "all": True}, {"type": "reject", "message": "no"}])

    def ask(request):
        asked.append(request)
        return dict(next(answers))
    current = {"class": "c"}
    approve = session_approver(db, "s1", "fall-2026", lambda: current["class"], ask=ask)
    assert approve(REQUEST) == {"type": "approve"}
    assert approve(REQUEST) == {"type": "approve"}
    current["class"] = "other"
    assert approve(REQUEST) == {"type": "reject", "message": "no"}
    assert len(asked) == 2
    rows = approvals_for(db, "s1", "fall-2026")
    assert [(r["class_id"], r["answer"], r["how"]) for r in rows] == [
        ("c", "approve", "student"), ("c", "approve", "accept_all"), ("other", "reject", "student")]
    assert rows[0]["path"] == "/fall-2026/c/notes.md" and rows[0]["tool"] == "edit_file"
    assert approvals_for(db, "s1", "fall-2026", "other")[0]["message"] == "no"


def test_a_check_off_is_saved_with_its_assignment(tmp_path):
    db = tmp_path / "a.sqlite"
    record_approval(db, {"name": "mark_done", "args": {"assignment": "HW4"}}, {"type": "reject"}, how="student",
                    student_id="s1", semester="fall-2026", class_id="c")
    row = approvals_for(db, "s1", "fall-2026")[0]
    assert (row["tool"], row["path"], row["answer"]) == ("mark_done", "HW4", "reject")


def test_any_answer_but_approve_is_saved_as_reject(tmp_path):
    db = tmp_path / "a.sqlite"
    record_approval(db, {"name": "write_file", "args": {}}, {"type": "edit"}, how="student",
                    student_id="s1", semester="fall-2026", class_id="c")
    assert approvals_for(db, "s1", "fall-2026")[0]["answer"] == "reject"


def test_the_page_and_the_terminal_chat_use_no_reader_mode_unless_told_not_to(monkeypatch):
    monkeypatch.delenv(ENV_VAR, raising=False)
    assert app_uses_no_reader()
    assert not app_uses_no_reader(reader_flag=True)
    for off in ("0", "false", "no"):
        monkeypatch.setenv(ENV_VAR, off)
        assert not app_uses_no_reader()
    monkeypatch.setenv(ENV_VAR, "1")
    assert app_uses_no_reader()
