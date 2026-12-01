"""The runtime context passed with every call to the agent.

The model never sees this object.
Our code and middleware read it, and Deep Agents passes it on to every subagent automatically.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Context:
    """Who is talking, and which class chat they are in."""

    student_id: str
    class_id: str
