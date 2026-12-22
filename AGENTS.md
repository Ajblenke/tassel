# Repository Guidelines

## Project Structure & Module Organization

This DATA 305 project builds a course assistant that switches personas by class and maintains course memory.
The Python runtime starts in `agent/`, upload intake in `intake/`, the local web app in `webapp/`, the pytest suite in `tests/`, and `pyproject.toml` defines dependencies and test discovery.

Read `docs/decisions.md` before you propose a design or record a choice: it holds the current rules and the open questions, and it wins over every other file.
Name a decision in plain words when you talk to Joseph, with any ID in brackets after the words.
Read `docs/meeting-notes-2026-11-19.md` for product scope, ownership, and shared interfaces.
Read `docs/memory-design.md` for the memory design and the frozen decision history, and `docs/requirements.md` for the course rubric.
Record research in `docs/research.md`.
Joseph owns the whole project and makes every decision since 2026-12-22; Nico Kaplun-Muller built the runtime, the demo and the install scripts, and keeps the credit.
The shared interfaces are in `docs/contracts.md`.

## Build, Test, and Development Commands

Run these commands from the repository root with Python 3.11 or newer.

- `uv sync` creates `.venv` and installs the runtime in editable mode with the versions in `uv.lock`, plus pytest.
- `uv add <package>==<version>` adds or changes a pin and updates `uv.lock`.
- `.venv/bin/pytest` runs the suite.
- `.venv/bin/pytest tests/test_smoke.py::test_packages_import` checks that the pinned packages import together.

## Coding Style & Testing

Use four spaces for Python indentation and `snake_case` for modules and functions.
Name pytest files `test_*.py` and test functions `test_*`.
Use synthetic fixtures and fake models for tests so the suite runs without API credentials.
Keep direct dependencies pinned in `pyproject.toml` and update pins in their own commits.
Write Markdown with one sentence per line, dates in `YYYY-MM-DD`, and tables for decisions.
Keep API keys in an ignored local `.env` file.

## Commit Guidelines

Use short, imperative commit subjects, such as “Add the Python project skeleton for the runtime.”
When Codex contributes to a commit, include `Co-authored-by: Codex <codex@openai.com>` once after a blank line at the end of the commit message.
Before each push: pull `main`, run `.venv/bin/pytest`, and keep the commit to one change.
Push to `main` without a pull request.
Record each decision in `docs/decisions.md` by its own steps, and fix any file the decision makes stale.
