"""Which folders each agent's file tools may use, checked against the class in the runtime context.

Deep Agents `permissions` rules are fixed when the agent is built, so they can only say
"some class's research folder". `FolderGuard` reads `class_id` from the runtime context on
every tool call, so a subagent working for one class can't touch another class's files.
Each subagent has both layers: static `permissions`, then this guard.
"""

import posixpath
from collections.abc import Awaitable, Callable, Sequence

from deepagents import FilesystemPermission
from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import ToolMessage
from langgraph.prebuilt.tool_node import ToolCallRequest
from langgraph.types import Command

# The built-in file tools, and the argument that holds the path in each.
READ_TOOLS = {"ls": "path", "read_file": "file_path", "glob": "path", "grep": "path"}
WRITE_TOOLS = {"write_file": "file_path", "edit_file": "file_path", "delete": "file_path"}

# Skills ship with the app (agent/skills/) and are mounted at /skills/ in every agent's backend.
SKILLS_MOUNT = "/skills/"


def _any_case(name: str) -> str:
    """A glob that matches `name` in any letter case, e.g. "md" -> "[Mm][Dd]"."""
    return "".join(f"[{c.upper()}{c.lower()}]" if c.isalpha() else c for c in name)


# No agent may write the shipped skills.
SKILLS_READ_ONLY = FilesystemPermission(operations=["write"], paths=[f"{SKILLS_MOUNT}**"], mode="deny")

# Uploads stay out of every agent except the reader (D23, D32).
# Any letter case, because macOS and Windows treat "Materials" and "materials" as the same folder.
MATERIALS = _any_case("materials")
NO_MATERIALS = FilesystemPermission(
    operations=["read", "write"], paths=[f"/**/{MATERIALS}", f"/**/{MATERIALS}/**"], mode="deny"
)


def class_folder(semester: str, subfolder: str) -> str:
    """A path template for one subfolder of the current class, filled in with `class_id` per call."""
    return f"/{semester}/{{class_id}}/{subfolder}"


def normalize(path: str) -> str:
    """Resolve "..", "//", backslashes and letter case, so a path is judged by where it leads."""
    # Strip leading slashes first: normpath keeps a leading "//" as it is.
    return posixpath.normpath("/" + str(path).replace("\\", "/").lstrip("/")).lower()


def is_inside(path: str, folder: str) -> bool:
    path, folder = normalize(path), normalize(folder)
    return path == folder or path.startswith(folder.rstrip("/") + "/")


def deny(request: ToolCallRequest, reason: str) -> ToolMessage:
    """The tool result the model gets instead of running a refused call."""
    return ToolMessage(
        content=f"Error: permission denied: {reason}.",
        tool_call_id=request.tool_call["id"],
        name=request.tool_call["name"],
        status="error",
    )


class FolderGuard(AgentMiddleware):
    """Allows file tool calls only inside the given folders.

    `read` and `write` are path templates; `{class_id}` is filled in from the runtime context.
    Write folders are also readable. Any other tool passes through untouched.
    """

    def __init__(self, agent: str, *, read: Sequence[str] = (), write: Sequence[str] = ()) -> None:
        super().__init__()
        self.agent = agent
        self.read = list(read)
        self.write = list(write)

    @property
    def name(self) -> str:
        # Middleware names must be unique within one agent, and this one runs on several subagents.
        return f"FolderGuard[{self.agent}]"

    def _denial(self, request: ToolCallRequest) -> ToolMessage | None:
        tool = request.tool_call["name"]
        if tool in WRITE_TOOLS:
            templates, arg = self.write, WRITE_TOOLS[tool]
        elif tool in READ_TOOLS:
            templates, arg = self.read + self.write, READ_TOOLS[tool]
        else:
            return None
        context = request.runtime.context if request.runtime else None
        class_id = getattr(context, "class_id", None)
        if not class_id:
            return deny(request, "no class_id in the runtime context")
        folders = [t.format(class_id=class_id) for t in templates]
        path = request.tool_call["args"].get(arg) or "/"
        if any(is_inside(path, folder) for folder in folders):
            return None
        where = ", ".join(f + "/" for f in folders) or "no folder"
        return deny(request, f"the {self.agent} may only {'write' if tool in WRITE_TOOLS else 'read'} in {where}")

    def wrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], ToolMessage | Command],
    ) -> ToolMessage | Command:
        return self._denial(request) or handler(request)

    async def awrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], Awaitable[ToolMessage | Command]],
    ) -> ToolMessage | Command:
        return self._denial(request) or await handler(request)
