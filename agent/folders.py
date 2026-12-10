"""Shared path rules and helpers for the agents' file tools.

The tool gate (`agent/gate.py`, `agent/policy.py`) decides each call per agent and class.
The static `FilesystemPermission` rules here are a second layer inside Deep Agents:
they are fixed when an agent is built, and they also filter what `ls`, `glob` and `grep` return.
"""

import posixpath

from deepagents import FilesystemPermission
from langchain_core.messages import ToolMessage
from langgraph.prebuilt.tool_node import ToolCallRequest

# The built-in file tools, and the argument that holds the path in each.
READ_TOOLS = {"ls": "path", "read_file": "file_path", "glob": "path", "grep": "path"}
WRITE_TOOLS = {"write_file": "file_path", "edit_file": "file_path", "delete": "file_path"}

# Skills ship with the app (agent/skills/) and are mounted at /skills/ in every agent's backend.
SKILLS_MOUNT = "/skills/"

# Where Deep Agents puts files it writes on its own: old messages, large tool results, binary content.
# It is backed by the chat's state (saved in the SQLite file), not the sandbox, and no agent may use it.
RUNTIME_MOUNT = "/.runtime/"
RUNTIME_PRIVATE = FilesystemPermission(
    operations=["read", "write"], paths=[RUNTIME_MOUNT.rstrip("/"), f"{RUNTIME_MOUNT}**"], mode="deny"
)


def _any_case(name: str) -> str:
    """A glob that matches `name` in any letter case, e.g. "md" -> "[Mm][Dd]"."""
    return "".join(f"[{c.upper()}{c.lower()}]" if c.isalpha() else c for c in name)


# No agent may write the shipped skills.
SKILLS_READ_ONLY = FilesystemPermission(operations=["write"], paths=[f"{SKILLS_MOUNT}**"], mode="deny")

# Uploads: only intake writes them. The main agent and the reader read them; the tool gate keeps each to its class.
# The artist and the researcher never open them (NO_MATERIALS).
# Any letter case, because macOS and Windows treat "Materials" and "materials" as the same folder.
MATERIALS = _any_case("materials")
NO_MATERIALS = FilesystemPermission(
    operations=["read", "write"], paths=[f"/**/{MATERIALS}", f"/**/{MATERIALS}/**"], mode="deny"
)
# The main agent's static rule keeps the write deny and drops the read deny, because static rules
# can't know the class; the tool gate does the per-class check alone.
NO_MATERIALS_WRITE = FilesystemPermission(
    operations=["write"], paths=[f"/**/{MATERIALS}", f"/**/{MATERIALS}/**"], mode="deny"
)


def normalize(path: str) -> str:
    """Resolve "..", "//", backslashes and letter case, so a path is judged by where it leads."""
    # Strip leading slashes first: normpath keeps a leading "//" as it is.
    return posixpath.normpath("/" + str(path).replace("\\", "/").lstrip("/")).lower()


def deny(request: ToolCallRequest, reason: str) -> ToolMessage:
    """The tool result the model gets instead of running a refused call."""
    return ToolMessage(
        content=f"Error: permission denied: {reason}.",
        tool_call_id=request.tool_call["id"],
        name=request.tool_call["name"],
        status="error",
    )
