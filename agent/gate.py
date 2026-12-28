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
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain.agents.middleware.human_in_the_loop import ToolApprovalRequest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.prebuilt.tool_node import ToolCallRequest
from langgraph.types import Command, interrupt

from agent.folders import deny, normalize
from agent.persona import append_to_system_message
from agent.policy import PATH_ARGS, POLICY, Rule, Verdict, allowed_folders, check, path_matches

if TYPE_CHECKING:
    from agent.guard import Guard


# How the approval dialog names each agent: "main" is an internal ID, not a word a student knows.
AGENT_NAMES = {"main": "main agent"}
RISK_TIERED_CLEAN_TOOLS = frozenset({"write_file", "edit_file"})


def agent_name(agent: str) -> str:
    """The agent's name as the student reads it."""
    return AGENT_NAMES.get(agent, agent)


def _turn_messages(request: ToolCallRequest) -> list[Any]:
    """Messages in the current turn, starting after the student's latest real message."""
    from agent.no_reader import COPY_NOTE_NAME

    state = getattr(request, "state", None) or {}
    messages = list(state.get("messages", []) if isinstance(state, dict) else getattr(state, "messages", []) or [])
    last_student = -1
    for i, msg in enumerate(messages):
        if isinstance(msg, HumanMessage) and msg.name != COPY_NOTE_NAME:
            last_student = i
    return messages[last_student + 1:]


def turn_taint_sources(
    request: ToolCallRequest,
    *,
    sandbox: Path | None,
    semester: str,
    class_id: str,
) -> list[str]:
    """Untrusted sources touched in the current turn: unknown-tier uploads or web_search.

    Returns a deduplicated list of human-readable source names. An empty list means the turn is clean.
    """
    from agent.sources import read_sources
    from agent.trace import grep_files

    turn = _turn_messages(request)
    if not turn:
        return []

    source_map: dict[str, tuple[str, str]] = {}
    if sandbox is not None:
        source_map = {normalize(p): (p, src) for p, src in read_sources(sandbox, semester, class_id)}
    unknown_by_name = {PurePosixPath(p).name: p for p, src in source_map.values() if src == "unknown"}

    results_by_id: dict[str, str] = {}
    for msg in turn:
        if isinstance(msg, ToolMessage) and msg.tool_call_id and msg.status != "error":
            results_by_id[msg.tool_call_id] = msg.text if isinstance(msg.content, str) else str(msg.content or "")

    taints: list[str] = []

    def add(label: str) -> None:
        if label and label not in taints:
            taints.append(label)

    def check_read_path(raw_path: str) -> None:
        if not raw_path:
            return
        norm = normalize(raw_path)
        if norm in source_map:
            listed, src = source_map[norm]
            if src == "unknown":
                add(f"{PurePosixPath(listed).name} (unknown upload)")
            return
        if path_matches(norm, "/**/materials/**"):
            # Fail closed: a file in materials/ with no verified provenance entry is treated as unknown.
            add(f"{PurePosixPath(norm).name or norm} (unverified upload)")

    for msg in turn:
        if not isinstance(msg, AIMessage):
            continue
        for tc in msg.tool_calls or []:
            name = tc.get("name") or ""
            args = tc.get("args") or {}
            tc_id = tc.get("id") or ""
            output = results_by_id.get(tc_id, "")
            if name == "web_search":
                query = str(args.get("query") or "").strip()
                add(f"web_search ({query[:60]})" if query else "web_search")
            elif name == "read_file":
                check_read_path(str(args.get("file_path") or ""))
            elif name == "grep":
                target = str(args.get("path") or "")
                target_norm = normalize(target) if target else ""
                if target_norm and (target_norm in source_map or PurePosixPath(target_norm).suffix):
                    check_read_path(target_norm)
                found_paths = grep_files(output)
                for found in found_paths:
                    check_read_path(found)
                for fname, listed in unknown_by_name.items():
                    if listed in output or fname in output:
                        add(f"{fname} (unknown upload)")
                if not source_map and output and target_norm and path_matches(target_norm, "/**/materials/**"):
                    add("materials (unverified upload)")
            elif name == "task":
                sub = str(args.get("subagent_type") or "")
                if sub == "researcher":
                    add("web_search (via researcher)")
                elif output:
                    if "http://" in output or "https://" in output:
                        add("web_search (via subagent)")
                    for fname, listed in unknown_by_name.items():
                        if listed in output or fname in output:
                            add(f"{fname} (unknown upload)")
    return taints


class ToolGate(AgentMiddleware):
    """Checks each tool call of one agent against the policy table."""

    def __init__(
        self,
        agent: str,
        semester: str,
        policy: tuple[Rule, ...] | None = None,
        guard: "Guard | None" = None,
        *,
        sandbox: Path | None = None,
        risk_tiered: bool = False,
    ) -> None:
        super().__init__()
        self.agent = agent
        self.semester = semester
        self.policy = policy if policy is not None else POLICY
        self.guard = guard
        self.sandbox = sandbox
        self.risk_tiered = risk_tiered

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
        if self.risk_tiered and verdict.action == "ask" and call["name"] in RISK_TIERED_CLEAN_TOOLS:
            taints = turn_taint_sources(request, sandbox=self.sandbox, semester=self.semester, class_id=class_id)
            if taints:
                return Verdict(
                    "ask",
                    f"this turn used untrusted source(s): {', '.join(taints)}",
                    verdict.rule,
                )
            return Verdict("allow", "clean turn with no unknown-origin uploads or web search", verdict.rule)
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
