# agent

This folder holds the course assistant runtime, its subagents, safety gates, and eval runners.

Start with [docs/decisions.md](../docs/decisions.md) for the current rules.
Use [CLAUDE.md](../CLAUDE.md) and [AGENTS.md](../AGENTS.md) for commands and project conventions.

## How a turn runs

1. `chat.py` or `webapp/server.py` calls the main agent built by `main.py`.
2. `persona.py` adds the class persona from `AGENTS.md` to each model call.
3. `context.py` carries the student, semester, and class values.
4. `policy.py` and `gate.py` check each tool call.
5. `provenance.py` and `sources.py` add source levels and conflict headers.
6. `progress.py` provides `mark_done` and `mark_not_done` for assignments.
7. Subagents handle reading, research, and study pages.
8. `trace.py` records steps, `usage.py` records tokens, and `storage.py` saves chats.

## Files

| File | What it does |
| --- | --- |
| `main.py` | Builds the main Deep Agents agent, backend, middleware, and permissions. |
| `chat.py` | Runs the terminal chat. |
| `persona.py` | Adds the class persona to every model call. |
| `context.py` | Validates student, semester, and class context. |
| `no_reader.py` | Default mode where the main agent reads its class uploads and asks before writes. |
| `reader.py` | Quarantined reader subagent used with `--reader`. |
| `researcher.py` | Web search subagent that writes notes under `research/`. |
| `artist.py` | Subagent that builds study pages under `artifacts/`. |
| `progress.py` | Assignment check-off tools for the main agent. |
| `policy.py` | Policy table for every agent and tool. |
| `gate.py` | Tool gate middleware that allows, denies, or asks. |
| `provenance.py` | Adds source and conflict headers to file reads. |
| `sources.py` | Loads each class's `sources.json` into prompts. |
| `approvals.py` | Saves approval answers in SQLite. |
| `storage.py` | Opens the SQLite checkpointer. |
| `usage.py` | Counts tokens and enforces the daily limit. |
| `trace.py` | Traces turns, tool calls, and refusals. |
| `gold.py` | Runs the gold questions. |
| `scenarios.py` | Runs the multi-turn scenario evals. |
| `judge.py` | Scores answers against gold answers. |
| `guard.py` | Optional guard screen for uploads and web text, off by default. |
| `screen_classifier.py` | Local injection classifier that runs before the guard model. |
| `classifier.py` | Trains and tests the request classifier (learning help, graded work, logistics). |
| `request_check.py` | Checks each request against the class's AI policy. Used only by `scenarios.py --classifier`, not by the app. |
| `ai_policies.json` | Each class's AI policy, for the request check. |
| `models.py` | Builds models, and sends them through OpenRouter when asked. |
| `pages.py` | Code checks on the artist's pages. |
| `attack_utility.py` | Helpers for paired utility-under-attack evals. |
| `checks.py` | Code checks on answers. |
| `folders.py` | Shared path rules and tool names. |
| `context_window.py` | Context-window helpers. |
| `timing.py` | Step timing middleware. |
| `prompts.py` | Base system prompts. |
| `search.py` | Web search backend setup. |
| `skills/artist/` | Page templates for the artist. |

## Tests

Run `.venv/bin/pytest` from the repo root.
The tests use fake models and need no API key.
See [tests/README.md](../tests/README.md) for the test map.
