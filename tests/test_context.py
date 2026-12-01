"""Tests for the runtime context: both IDs are checked before they reach a thread key or a folder name."""

import pytest

from agent.context import Context
from agent.main import thread_id_for


@pytest.mark.parametrize("student_id", ["s1", "student-1", "A01234567", "jane_doe", "x" * 64])
def test_valid_student_ids(student_id):
    assert thread_id_for(Context(student_id, "linear-algebra")) == f"{student_id}:linear-algebra"


@pytest.mark.parametrize(
    "student_id",
    ["", "s1:linear-algebra", "../other", "a/b", "a\\b", "jane doe", ".hidden", "-flag", "x" * 65, "s1\n", None],
    ids=["empty", "colon", "dot-dot", "slash", "backslash", "space", "leading-dot", "leading-hyphen", "too-long",
         "newline", "not-a-string"],
)
def test_invalid_student_ids_are_refused(student_id):
    # A colon would let "a:b" + "c" and "a" + "b:c" share a thread key; slashes and dots could leave a folder.
    with pytest.raises(ValueError, match="student_id"):
        Context(student_id, "linear-algebra")


@pytest.mark.parametrize("class_id", ["", "Linear-Algebra", "../x", "a/b", "a b", "-x"])
def test_invalid_class_ids_are_refused(class_id):
    with pytest.raises(ValueError, match="class_id"):
        Context("s1", class_id)
