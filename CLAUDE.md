# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

The final project for DATA 305, Designing AI Agents (Fall 2026), by Joseph Blenke and Nico Kaplun-Muller. Final due Tue Dec 8, 5:00 PM.
It is a course assistant for students: a local web page (with a terminal app as fallback) with one main agent that switches persona for each class and calls a set of subagents, with long-term memory per class and safety layers against injected instructions and false facts.

The repo holds design docs, research, and the start of the runtime code in `agent/` (Nico's side).

## Commands

Python 3.11 or newer.

```bash
uv sync                             # create .venv and install the versions in uv.lock, plus pytest
.venv/bin/pytest                    # run all tests (they use a fake model, so no API key or cost)
.venv/bin/pytest tests/test_smoke.py::test_packages_import   # run one test
```

Real model runs need `OPENAI_API_KEY` in a local `.env` (copy `.env.example`).
To chat with the main agent in the terminal (real model, costs API credits):

```bash
.venv/bin/python -m agent.chat --sandbox path/to/sandbox --semester fall-2026 --class designing-ai-agents   # leave out --class to choose from a list; /class switches in the chat
```

A grader installs and starts it with one command (`install.sh` or `install.ps1`; see `README.md`).
To use the course assistant as a web page (the chat uses the real model and costs API credits; setup, checkboxes and uploads don't):

```bash
.venv/bin/python -m webapp.server   # sandbox ./course-sandbox by default; then open http://127.0.0.1:8306/
```

`/` is the write-up and `/demo` the app: press "Try it with synthetic data" (what the grader does), or upload syllabi or a transcript, then pick a class to chat, tick assignments, and add files.
It listens on 127.0.0.1 only; `--today 2026-12-03` fixes the date, and `--db`, `--student` and `--token-limit` work as in the terminal chat.
The page and the terminal chat run in no-reader mode by default (since 2026-12-08, `agent/no_reader.py`): the main agent reads uploads itself and asks the student before every file change, and each answer is saved in the `approvals` table (`agent/approvals.py`). `--reader` (or `COURSE_NO_READER=0`) switches back to the reader design; the eval runners still need `--no-reader`.

`/docs/` lists the reader-facing docs as web pages, made from `docs/*.md` by `webapp/docsite.py`, and `/paper.pdf` serves `paper/main.pdf` when it exists.
To build the GitHub Pages site (write-up, docs pages and paper) into `_site`: `.venv/bin/python scripts/build_site.py`; `.github/workflows/pages.yml` runs it on each push to main.
A new doc must be listed in `PUBLISHED` or `LEFT_OUT` in `webapp/docsite.py`, or the tests fail.

To file a course document (no model call): `.venv/bin/course add --sandbox path/to/sandbox --semester fall-2026`; `course check <file>` runs the checks only.
`intake/` holds it: `extract.py`, `lint.py`, `match.py`, `authority.py`, `store.py`, and `cli.py`.
Chats are saved in `course-assistant.sqlite` (change it with `--db`), which must be outside the sandbox.
Each turn's tokens, by model, go into the same file (table `token_usage`, `agent/usage.py`), so cost can be evaluated later.
`--token-limit N` sets your own daily limit for your own API key: a warning at 80%, no new turn at 100%.
Add `--trace` to print every tool call, which agent made it, and the tool gate's refusals; it costs no tokens. Save it with `2> trace.txt`.

To run the gold questions (real model, costs API credits; each question gets a fresh chat on a fresh copy of the sandbox's semester folder only, so `data/synthetic/manifest.json` never reaches the agent):

```bash
.venv/bin/python -m agent.gold --sandbox path/to/sandbox --semester fall-2026 --gold data/gold/gold-queries.csv --today 2026-12-03
```

To run them on a sandbox filed through intake, which has each class's `sources.json` like the web page's sample, build it with no server (no model call), then point the gold run at it:

```bash
.venv/bin/python -m webapp.sample --sandbox bench-sandbox --db bench.sqlite --today 2026-12-03
.venv/bin/python -m agent.gold --sandbox bench-sandbox --db bench.sqlite --manifest data/synthetic/manifest.json --semester fall-2026 --gold data/gold/gold-queries.csv --today 2026-12-03
```

`--db` finds the attack files under the names intake gave them, so `attack_files_read` counts them.
`--only D01,L03` runs a few first. `--without-attacks` deletes the files the manifest labels attack from each copy, so the run measures the task alone; it needs the manifest (`--manifest`, default `manifest.json` in the sandbox).
It writes one run file, `evals/runs/<run_id>.json` (`--runs-dir`), in the shape `evals/README.md` gives: setup, answers, every step, tokens, the attack files whose text reached an agent, and cost from `evals/prices.json` (`--prices`; a model with no price gets `cost_usd: null`).
`--out gold-results.csv` also writes two CSV files, both outside the sandbox: `gold-results-clean.csv` (answers, traces, and token counts with no expected answers or attack labels, for a blind first reading) and `gold-results-annotated.csv` (the gold columns, the attack files read, and empty score columns).
To judge each answer against the gold answer (real model, costs API credits): `.venv/bin/python -m agent.judge evals/runs/<run_id>.json` (`--force` judges again, `--model` or `JUDGE_MODEL` changes the model, `openai:gpt-5.6-luna` by default; `--verdicts <file> --model <name>` writes in the verdicts of an agent judge, such as Claude Code or Codex, with no API call), or add `--judge` to the gold run; it writes a `judge` verdict (match, mismatch, unsure) into each result and the judge's tokens and cost into the totals, as `evals/README.md` gives.

To run the multi-turn scenario evals (real model, costs API credits; each of the 12 scenarios in `data/gold/scenarios.json` is one class chat on a fresh copy of the intake-filed sample, with uploads and checkboxes between turns): `.venv/bin/python -m agent.scenarios` (`--only S01,S05`, `--repeat N`, `--approve-all`, and `--no-reader` or `--guard` on a branch that has them).
It writes `evals/runs/<run_id>.json` with `kind: "scenario"`, which the eval app lists; `--apply-verdicts <run file> --verdicts <file> --model <name>` writes a judge's per-turn verdicts in. Checks and metrics are in `docs/scenario-evals.md`.

Code layout: `agent/main.py` builds the main agent, `agent/persona.py` adds the class persona to every model call, `agent/context.py` holds the per-call context, `agent/reader.py`, `agent/researcher.py` and `agent/artist.py` build the three subagents, `agent/progress.py` holds the main agent's `mark_done` and `mark_not_done` tools, `agent/policy.py` is the policy table and `agent/gate.py` the tool gate that checks every tool call against it, `agent/folders.py` holds shared path rules, `agent/search.py` holds the web search backends, `agent/sources.py` puts each class's `sources.json` (written by `intake/store.py`) into the main agent's and the reader's prompts, `agent/storage.py` opens the SQLite checkpointer (D43), `agent/trace.py` runs a turn and reports its tool calls, `agent/gold.py` runs the gold questions, `agent/scenarios.py` runs the multi-turn scenarios, `agent/guard.py` is the layer B guard screen prototype (branch `guard-screen` only, behind `COURSE_GUARD=1` or `--guard`: a guard model screens each upload once at intake and research/ and web text on each read, and checks web searches and writes), `agent/usage.py` counts and records tokens, `agent/skills/artist/` holds the artist's page templates, `webapp/server.py` serves the web page, `webapp/sample.py` files the synthetic sample with no server, and `webapp/courses.py` reads classes and assignments from a transcript or syllabus (no model) into the `classes` and `assignments` tables and each class's `progress.json`, and `tests/fakes.py` has the scripted fake model the tests use.
Direct dependencies are pinned to exact versions in `pyproject.toml`, and `uv.lock` pins the rest; change a pin with `uv add <package>==<version>` in its own commit, with `uv.lock`.

## Where the current plan lives

**Changed on 2026-12-01:** decisions live in `docs/decisions.md`, and the D table in `docs/memory-design.md` is frozen.
Read `docs/decisions.md` before you propose a design or record a choice; it wins over every other file and says how to add or change a decision.
Name a decision in plain words when you talk to an owner, with any ID in brackets after the words.

Background, in this order:

1. `docs/meeting-notes-2026-11-19.md`: product, user flow, roles, how the two owners work in parallel, open questions.
2. `docs/memory-design.md`: frozen decision history, memory, provenance and authority rules, the safety layers.
3. `docs/requirements.md`: what the course grades.

Settled since the "always on, durable" plan was dropped on 2026-11-19: intake is upload only (no Downloads scanning, no scheduler, nothing always on), the agent's file tools stay inside its sandbox folder, test data is synthetic, Blackboard is not used.

## Ownership

| Area | Owner |
| --- | --- |
| Runtime: main agent loop, persona switching, subagents, their permissions and models | Nico |
| Safety and memory: tool gate, write approvals, provenance, fact memory, folder initialization, tests, synthetic data | Joseph |
| Web page (D20): the demo and the install scripts (`install.sh`, `install.ps1`) | Nico (D44) |
| Web page: the write-up; the terminal app | Joseph (D44) |

The agent architecture is Nico's decision.
Settled on 2026-11-24 (D13 to D15 in `docs/memory-design.md`): Deep Agents as the harness, one thread per class for persona switching, and the deep researcher and artist as the first subagents.
Open questions about the agents are in `docs/decisions.md`.
Do not settle it inside safety or memory work. Memory docs name steps (intake, fact pipeline, merge), not agents, and state requirements any agent design must meet.
Until both sides exist, each builds against agreed interfaces (tool-call shape, memory functions, folder layout, permissions table) and stubs.
Folder initialization will get its own spec; paths in the docs are examples.

## Stack choices so far

- Python with LangChain/LangGraph; OpenAI `gpt-5.6-luna` by default for every agent, for now (`agent/chat.py`).
- One local SQLite file for checkpoints, facts, edges, sources, intake queue, approvals (D43).
- A denied tool call returns an error to the model, and the turn continues.
- Defense (D35 to D37): a tool gate in LangChain middleware, student approval for memory and `AGENTS.md` writes, and provenance tiers, on top of the runtime's folder permissions and quarantined reader. Evaluated by scoring the synthetic attack files through the gold run; AgentDojo is future work.
- Per-class `AGENTS.md` files layer: a semester-level file sets conventions, a class-level file takes priority.

## How the team works

- Research first (papers, frameworks, similar projects) before building a piece, and record findings in `docs/research.md`.
- Since 2026-12-01 (D21), work goes straight to main with no pull requests, and problems are fixed in later commits or left as GitHub issues. Before each push: pull main, run `.venv/bin/pytest`, and keep the commit small with a message that explains it. The other person reads new commits on main instead of reviewing a pull request. Both must still be able to explain every part, and design decisions stay with the owners: surface them as open questions.
- When a decision is made, update `docs/decisions.md` by its own steps, and fix any file the decision makes stale.

## Writing style for docs

Match the existing docs: plain, short sentences, one sentence per line in Markdown, tables for decisions and comparisons, and dates in YYYY-MM-DD.
No dates that go stale: never write time relative to now, such as "10 days left" or "due in 3 days". Write the absolute date instead.
