"""The runtime context passed with every call to the agent.

The model never sees this object.
Our code and middleware read it, and Deep Agents passes it on to every subagent automatically.
"""

import re
from dataclasses import dataclass

# Class IDs become folder names, so only simple slugs such as "designing-ai-agents".
# This also stops paths like "../other-student".
CLASS_ID = re.compile(r"[a-z0-9][a-z0-9-]*")

# Semesters are folder names and part of thread keys, so the same simple slugs: "fall-2026".
SEMESTER = CLASS_ID

# Student IDs go into thread keys ("<student_id>:<semester>:<class_id>") and may become folder names (F1).
# Letters in either case, digits, "-" and "_", up to 64 characters: no ":", "/", "." or spaces,
# so one student's key can't be read as another's and an ID can't climb out of a folder.
STUDENT_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")


@dataclass(frozen=True)
class Context:
    """Who is talking, and which class chat they are in. Both IDs are checked when it is made."""

    student_id: str
    class_id: str

    def __post_init__(self) -> None:
        if not isinstance(self.student_id, str) or not STUDENT_ID.fullmatch(self.student_id):
            raise ValueError(
                f"Invalid student_id {self.student_id!r}: use up to 64 letters, digits, hyphens, and underscores."
            )
        if not isinstance(self.class_id, str) or not CLASS_ID.fullmatch(self.class_id):
            raise ValueError(f"Invalid class_id {self.class_id!r}: use lowercase letters, digits, and hyphens.")


def check_semester(semester: str) -> str:
    """Return the semester, or raise ValueError if it isn't a simple slug such as "fall-2026"."""
    if not isinstance(semester, str) or not SEMESTER.fullmatch(semester):
        raise ValueError(f"Invalid semester {semester!r}: use lowercase letters, digits, and hyphens.")
    return semester
