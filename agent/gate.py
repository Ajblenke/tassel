"""The tool gate: checks every tool call against the policy table before it runs (D35 layer A).

Every agent gets its own `ToolGate`, so the gate knows which agent is calling.
The class comes from the runtime context on each call, so one class's subagent can't touch another class's files.

- allow: the tool runs.
- deny: the tool doesn't run, and the model gets an error result; the turn goes on (D42).
- ask: the graph pauses with a LangGraph interrupt, and the student answers it.
  The interrupt value has the same shape as LangChain's `ToolApprovalRequest`
  (`type`, `tool_call_id`, `name`, `args`, `description`), so the terminal app handles one approval shape.
  Resume with `Command(resume={"type": "approve"})`, or `{"type": "reject", "message": "..."}`.
  Anything other than "approve" counts as a no. Pausing needs a checkpointer.

On resume LangGraph runs the gate again from the top, and `interrupt()` then returns the answer.
So nothing with a side effect (such as an audit log line) may happen before the interrupt.
"""

from collections.abc import Awaitable, Callable

from langchain.agents.middleware import AgentMiddleware
from langchain.agents.middleware.human_in_the_loop import ToolApprovalRequest
from langchain_core.messages import ToolMessage
from langgraph.prebuilt.tool_node import ToolCallRequest
from langgraph.types import Command, interrupt

from agent.folders import deny
from agent.policy import POLICY, Rule, Verdict, check


class ToolGate(AgentMiddleware):
    """Checks each tool call of one agent against the policy table."""

    def __init__(self, agent: str, semester: str, policy: tuple[Rule, ...] | None = None) -> None:
        super().__init__()
        self.agent = agent
        self.semester = semester
        self.policy = policy if policy is not None else POLICY

    @property
    def name(self) -> str:
        # Middleware names must be unique within one agent, and a gate runs on each agent.
        return f"ToolGate[{self.agent}]"

    def verdict(self, request: ToolCallRequest) -> Verdict:
        context = request.runtime.context if request.runtime else None
        class_id = getattr(context, "class_id", None)
        if not class_id:
            return Verdict("deny", "no class_id in the runtime context", None)
        call = request.tool_call
        return check(self.agent, call["name"], call["args"], semester=self.semester, class_id=class_id, policy=self.policy)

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
            description=f"The {self.agent} wants to use {call['name']}: {verdict.reason}.",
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
