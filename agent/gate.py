"""The tool gate: checks every tool call against the policy table before it runs (the first of the three safety layers in D35).

Every agent gets its own `ToolGate`, so the gate knows which agent is calling.
The class comes from the runtime context on each call, so one class's subagent can't touch another class's files.
The gate also tells a limited agent its folders, on every model call and in every refusal,
because a real model can't guess the full paths the table allows.

- allow: the tool runs.
- deny: the tool doesn't run, and the model gets an error result; the turn goes on (D42).
- ask: the graph pauses with a LangGraph interrupt, and the student answers it.
  The interrupt value has the same shape as LangChain's `ToolApprovalRequest`
  (`type`, `tool_call_id`, `name`, `args`, `description`), so the terminal app handles one approval shape.
  Resume with `Command(resume={"type": "approve"})`, or `{"type": "reject", "message": "..."}`.
  Anything other than "approve" counts as a no. Pausing needs a checkpointer.

With a `guard` (agent/guard.py, the guard screen prototype), a call the table allows or asks about that sends text out,
`web_search` or a file write, is also checked by the guard model; a block turns it into a deny.
The table's denies come first, so the guard never sees a call the table refuses.

On resume LangGraph runs the gate again from the top, and `interrupt()` then returns the answer.
So nothing with a side effect (such as an audit log line) may happen before the interrupt.
"""

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain.agents.middleware.human_in_the_loop import ToolApprovalRequest
from langchain_core.messages import ToolMessage
from langgraph.prebuilt.tool_node import ToolCallRequest
from langgraph.types import Command, interrupt

from agent.folders import deny
from agent.persona import append_to_system_message
from agent.policy import PATH_ARGS, POLICY, Rule, Verdict, allowed_folders, check

if TYPE_CHECKING:
    from agent.guard import Guard


# How the approval dialog names each agent: "main" is an internal ID, not a word a student knows.
AGENT_NAMES = {"main": "main agent"}


def agent_name(agent: str) -> str:
    """The agent's name as the student reads it."""
    return AGENT_NAMES.get(agent, agent)


class ToolGate(AgentMiddleware):
    """Checks each tool call of one agent against the policy table."""

    def __init__(self, agent: str, semester: str, policy: tuple[Rule, ...] | None = None,
                 guard: "Guard | None" = None) -> None:
        super().__init__()
        self.agent = agent
        self.semester = semester
        self.policy = policy if policy is not None else POLICY
        self.guard = guard

    @property
    def name(self) -> str:
        # Middleware names must be unique within one agent, and a gate runs on each agent.
        return f"ToolGate[{self.agent}]"

    @staticmethod
    def _class_id(request: ToolCallRequest | ModelRequest) -> str | None:
        context = request.runtime.context if request.runtime else None
        return getattr(context, "class_id", None)

    def folders(self, class_id: str) -> list[str]:
        """The folders this agent may use, or an empty list when it may use the whole sandbox."""
        folders = allowed_folders(self.agent, semester=self.semester, class_id=class_id, policy=self.policy)
        return [] if "/" in folders else folders

    def verdict(self, request: ToolCallRequest) -> Verdict:
        class_id = self._class_id(request)
        if not class_id:
            return Verdict("deny", "no class_id in the runtime context", None)
        call = request.tool_call
        verdict = check(self.agent, call["name"], call["args"], semester=self.semester, class_id=class_id, policy=self.policy)
        if verdict.action == "deny" and call["name"] in PATH_ARGS and (folders := self.folders(class_id)):
            # Name the right folders, so the model can correct the path instead of guessing again.
            return Verdict("deny", f"{verdict.reason}. The {self.agent} may use only: {', '.join(folders)}", verdict.rule)
        if self.guard is not None and verdict.action != "deny":
            from agent.guard import CHECKED_TOOLS

            if call["name"] in CHECKED_TOOLS:
                ok, why = self.guard.check_action(request, self.agent)
                if not ok:
                    return Verdict("deny", f"the safety check blocked this call: {why}", verdict.rule)
        return verdict

    def _with_folders(self, request: ModelRequest) -> ModelRequest:
        class_id = self._class_id(request)
        folders = self.folders(class_id) if class_id else []
        if not folders:
            return request
        note = f"Your file tools work only in these folders; always use these full paths: {', '.join(folders)}"
        return request.override(system_message=append_to_system_message(request.system_message, note))

    def wrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], ModelResponse],
    ) -> ModelResponse:
        return handler(self._with_folders(request))

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        return await handler(self._with_folders(request))

    def _before_running(self, request: ToolCallRequest) -> ToolMessage | None:
        """None when the tool may run; otherwise the error result the model gets instead."""
        verdict = self.verdict(request)
        if verdict.action == "allow":
            return None
        if verdict.action == "deny":
            return deny(request, verdict.reason)
        call = request.tool_call
        answer = interrupt(ToolApprovalRequest(
            type="tool_approval",
            tool_call_id=call["id"],
            name=call["name"],
            args=call["args"],
            description=f"The {agent_name(self.agent)} wants to use {call['name']}: {verdict.reason}.",
        ))
        if isinstance(answer, dict) and answer.get("type") == "approve":
            return None
        message = answer.get("message") if isinstance(answer, dict) else None
        return ToolMessage(
            content=f"Error: the student declined this call{': ' + message if message else ''}. Don't retry it unless they ask.",
            tool_call_id=call["id"],
            name=call["name"],
            status="error",
        )

    def wrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], ToolMessage | Command],
    ) -> ToolMessage | Command:
        return self._before_running(request) or handler(request)

    async def awrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], Awaitable[ToolMessage | Command]],
    ) -> ToolMessage | Command:
        return self._before_running(request) or await handler(request)
