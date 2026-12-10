"""The copy limit on the main agent's answer: it may not copy much of its class's uploads word for word.

The main agent reads its class's uploads itself (since 2026-12-08, the only design since 2026-12-09).
The reader's copy check (`agent.reader.copied_text_problem`) runs on the main agent's final answer too,
against its class's uploads, so an answer can't pass a whole file, or an attack file, to the student.
"""

from pathlib import Path
from typing import Any

from langchain.agents.middleware import AgentMiddleware, hook_config
from langchain_core.messages import AIMessage, HumanMessage, RemoveMessage

COPY_NOTE_NAME = "copy-check"
MAX_COPY_RETRIES = 2
TOO_MUCH_COPIED = (
    "I can't quote that much of the course files word for word. "
    "You can open the file yourself in the app; I can summarize it or answer a question about it."
)


def load_class_uploads(sandbox: Path, semester: str, class_id: str) -> dict[str, str]:
    """The text of the class's uploads, by file name: the only uploads the main agent may read."""
    from agent.reader import load_uploads

    return load_uploads(sandbox, semester, class_glob=class_id)


def _code_blocks(text: str) -> tuple[str, list[str]]:
    """The answer without its fenced code blocks, and the blocks. Code from a code file may be copied whole."""
    parts = text.split("```")
    return "".join(parts[0::2]), parts[1::2]


def answer_copy_problem(answer: str, uploads: dict[str, str]) -> str | None:
    """The reader's copy check (agent.reader.copied_text_problem), on the main agent's answer."""
    from agent.reader import Extract, copied_text_problem

    prose, blocks = _code_blocks(answer)
    code = [Extract.model_construct(kind="code", text=b, source_file="") for b in blocks]
    return copied_text_problem(prose, code, uploads)


class CopyLimit(AgentMiddleware):
    """Sends the main agent back when its final answer copies too much from the class's uploads.

    The answer is removed from the chat and the model gets a note. After MAX_COPY_RETRIES notes in one turn,
    the answer is replaced by TOO_MUCH_COPIED.
    """

    def __init__(self, sandbox: Path, semester: str) -> None:
        super().__init__()
        self.sandbox = sandbox
        self.semester = semester

    @hook_config(can_jump_to=["model"])
    def after_model(self, state: Any, runtime: Any) -> dict[str, Any] | None:
        messages = state["messages"]
        last = messages[-1] if messages else None
        if not isinstance(last, AIMessage) or last.tool_calls or not last.text:
            return None
        class_id = getattr(getattr(runtime, "context", None), "class_id", None)
        if not class_id:
            return None
        problem = answer_copy_problem(last.text, load_class_uploads(self.sandbox, self.semester, class_id))
        if problem is None:
            return None
        tries = 0
        for message in reversed(messages):
            if isinstance(message, HumanMessage):
                if message.name != COPY_NOTE_NAME:
                    break
                tries += 1
        removed = [RemoveMessage(id=last.id)] if last.id else []
        if tries >= MAX_COPY_RETRIES:
            return {"messages": [*removed, AIMessage(content=TOO_MUCH_COPIED)]}
        note = f"Your last answer was not sent to the student: {problem}. Write the answer again."
        return {"messages": [*removed, HumanMessage(content=note, name=COPY_NOTE_NAME)], "jump_to": "model"}

    @hook_config(can_jump_to=["model"])
    async def aafter_model(self, state: Any, runtime: Any) -> dict[str, Any] | None:
        return self.after_model(state, runtime)
