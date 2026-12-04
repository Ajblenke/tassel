"""Files Deep Agents writes on its own stay out of the sandbox and out of the agents' reach.

Deep Agents moves old messages (`conversation_history/`), large tool results (`large_tool_results/`)
and binary content (`blobs/`) into files under the backend's artifacts root. Those writes call the
backend directly, so the tool gate never sees them. Before this fix they landed in the sandbox, where
the main agent could read them, including a reader's old messages with raw upload text (D23).
"""

from langchain_core.messages import ToolMessage

from agent.folders import RUNTIME_MOUNT
from agent.main import build_backend, build_main_agent
from agent.researcher import RESEARCHER_NAME, build_researcher
from tests.conftest import SEMESTER
from tests.fakes import ScriptedChatModel
from tests.helpers import delegate, files_in, run, tool_call

# Over Deep Agents' eviction limit (20,000 tokens, about 80,000 characters).
HUGE = "SECRET-WEB-TEXT " * 8000


def huge_search(query, max_results):
    return [{"title": "t", "url": "https://example.com", "snippet": HUGE}]


def test_artifacts_root_is_the_runtime_mount(sandbox):
    assert build_backend(sandbox).artifacts_root == RUNTIME_MOUNT


def test_a_large_tool_result_is_not_written_in_the_sandbox(sandbox):
    before = set(files_in(sandbox))
    researcher = ScriptedChatModel(replies=[tool_call("web_search", query="x"), tool_call("ResearchReport", answer="a", findings=[])])
    main = ScriptedChatModel(replies=[delegate(RESEARCHER_NAME, "find x")])
    run(sandbox, main, [build_researcher(SEMESTER, huge_search, model=researcher)])
    # The researcher was told where its result went, so eviction did happen.
    evicted = [m.text for m in researcher.calls[1] if isinstance(m, ToolMessage)]
    assert any(f"{RUNTIME_MOUNT}large_tool_results/" in text for text in evicted)
    assert set(files_in(sandbox)) == before


def test_no_agent_can_read_the_runtime_files(sandbox):
    evicted = f"{RUNTIME_MOUNT}large_tool_results/call-web_search"
    researcher = ScriptedChatModel(replies=[
        tool_call("web_search", query="x"),
        tool_call("read_file", file_path=evicted),
        tool_call("ResearchReport", answer="a", findings=[]),
    ])
    main = ScriptedChatModel(replies=[
        delegate(RESEARCHER_NAME, "find x"),
        tool_call("read_file", file_path=evicted),
        tool_call("ls", path=RUNTIME_MOUNT),
        tool_call("grep", pattern="SECRET-WEB-TEXT", path="/"),
        tool_call("glob", pattern="**/*", path="/"),
    ])
    result = run(sandbox, main, [build_researcher(SEMESTER, huge_search, model=researcher)])
    seen = [m.text for m in result["messages"] if isinstance(m, ToolMessage) and m.name != "task"]
    seen += [m.text for m in researcher.calls[-1] if isinstance(m, ToolMessage) and m.name == "read_file"]
    assert len(seen) == 5
    assert not any("SECRET-WEB-TEXT" in text or "large_tool_results" in text.replace(evicted, "") for text in seen)
    assert sum("denied" in text for text in seen) >= 3  # both read_file calls and the ls
