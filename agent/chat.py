"""Chat with the main agent in the terminal, one class at a time.

Usage:
    .venv/bin/python -m agent.chat --sandbox path/to/sandbox --semester fall-2026 --class designing-ai-agents

Needs OPENAI_API_KEY, from the environment or a local .env file.
AGENT_MODEL, ARTIST_MODEL, READER_MODEL and RESEARCHER_MODEL set each agent's model (D25):
agents that make decisions about the material get a strong model, agents that only collect it a small one.
"""

import argparse
import os
from pathlib import Path

from agent.context import Context
from agent.artist import build_artist
from agent.main import build_main_agent, thread_id_for
from agent.reader import build_reader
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

    try:
        context = Context(student_id=args.student, class_id=args.class_id)
    except ValueError as error:
        parser.error(str(error))

    load_dotenv()
    sandbox = args.sandbox.resolve()
    # D25: the main agent and the artist decide, so a strong model; the reader and researcher collect, so a small one.
    model = os.environ.get("AGENT_MODEL", "openai:gpt-4o")
    subagents = [
        build_reader(sandbox, args.semester, model=os.environ.get("READER_MODEL", "openai:gpt-4o-mini")),
        build_researcher(args.semester, duckduckgo_search, model=os.environ.get("RESEARCHER_MODEL", "openai:gpt-4o-mini")),
        build_artist(sandbox, args.semester, model=os.environ.get("ARTIST_MODEL", "openai:gpt-4o")),
    ]
    agent = build_main_agent(model, sandbox, args.semester, subagents=subagents)
    config = {"configurable": {"thread_id": thread_id_for(context)}}

    print(f"Chatting about {args.class_id} with {model}. Empty line to quit.")
    while (text := input("> ").strip()):
        result = agent.invoke({"messages": [{"role": "user", "content": text}]}, context=context, config=config)
        print(result["messages"][-1].text)


if __name__ == "__main__":
    main()
