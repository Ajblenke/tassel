"""Chat with the main agent in the terminal, one class at a time.

Usage:
    .venv/bin/python -m agent.chat --sandbox path/to/sandbox --semester fall-2026 --class designing-ai-agents

Needs OPENAI_API_KEY, from the environment or a local .env file.
AGENT_MODEL sets the main agent's model and RESEARCHER_MODEL the researcher's (D25).
"""

import argparse
import os
from pathlib import Path

from agent.context import Context
from agent.main import build_main_agent, thread_id_for
from agent.researcher import build_researcher
from agent.search import duckduckgo_search


def load_dotenv(path: Path = Path(".env")) -> None:
    """Read KEY=VALUE lines from .env into the environment, without overriding what is already set."""
    if not path.is_file():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


def main() -> None:
    parser = argparse.ArgumentParser(description="Chat with the course assistant about one class.")
    parser.add_argument("--sandbox", type=Path, required=True, help="folder the agent works in")
    parser.add_argument("--semester", required=True, help="semester folder inside the sandbox, e.g. fall-2026")
    parser.add_argument("--class", dest="class_id", required=True, help="class folder, e.g. designing-ai-agents")
    parser.add_argument("--student", default="student-1")
    args = parser.parse_args()

    load_dotenv()
    model = os.environ.get("AGENT_MODEL", "openai:gpt-4o")
    # The researcher only searches and returns snippets, so a cheaper model is enough (D25).
    researcher_model = os.environ.get("RESEARCHER_MODEL", "openai:gpt-4o-mini")
    researcher = build_researcher(args.semester, duckduckgo_search, model=researcher_model)
    agent = build_main_agent(model, args.sandbox.resolve(), args.semester, subagents=[researcher])
    context = Context(student_id=args.student, class_id=args.class_id)
    config = {"configurable": {"thread_id": thread_id_for(context)}}

    print(f"Chatting about {args.class_id} with {model}. Empty line to quit.")
    while (text := input("> ").strip()):
        result = agent.invoke({"messages": [{"role": "user", "content": text}]}, context=context, config=config)
        print(result["messages"][-1].text)


if __name__ == "__main__":
    main()
