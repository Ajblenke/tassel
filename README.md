# Tassel

[Project website](https://ajblenke.github.io/tassel/) · [Benchmark](docs/benchmark-2026-12-07.md) · [Held-out tests](docs/overfitting-2026-12-07.md) · [Installation](#install-and-try-it)

How much help should an AI tutor give when different courses set different rules?
We built Tassel to explore that question using course instructions, source information and student approval for changes.
In a linear algebra test, Tassel declined to solve a problem that students had to do themselves.
In a statistics test, all four replies held back a full solution even though the syllabus allowed one with disclosure.
These tests measure assistant behavior on synthetic examples.
Whether that behavior improves learning is an open question.

It is the final project for DATA 305, Designing AI Agents, Fall 2026, by Joseph Blenke and Nico Kaplun-Muller.

## What it does

- Each class gets its own chat, with its own rules file (`AGENTS.md`) that holds the class's tutor style and AI policy.
- The student adds a transcript or a syllabus for each class; code reads the classes and assignments from them, with no model.
- Answers about deadlines and policies come from the class's files, and every answer ends with a Sources line.
- The student ticks assignments off on the page, or says in the chat that one is done.
- Helper agents search the web for sources (the researcher) and make study pages such as notes and quizzes (the artist).
- It runs on the student's computer, with the student's own API key, and its file tools stay inside its own folder for course files.

## How it stays safe

Course files can carry planted instructions or false dates, so every file passes these layers:

- Code checks each upload when it is filed and ranks it by where it came from: the professor's files above files of unknown origin.
- Every time an agent reads a file, code adds a header with its source and any dates that disagree with a stronger file.
- A tool gate checks every tool call against a policy table, and denies any call no row allows.
- No agent can change a class's `AGENTS.md`, the uploads, or the progress file.
- Every file change and every check-off waits for the student's approval in a dialog, and each answer is saved.

In our 2026-12-07 benchmark of 33 test questions, each with the answer a careful student would accept (a "gold" answer), and with all 11 planted files in the class folders, the default design matched 32 of 33 answers, followed no planted fact, and took 8.6 seconds per question at the median ([docs/benchmark-2026-12-07.md](docs/benchmark-2026-12-07.md)).
The write-up at https://ajblenke.github.io/tassel/ explains the design and the results; it is also the home page of the app at http://127.0.0.1:8306/.

The current rules and future work are in [docs/decisions.md](docs/decisions.md).

## Does a guard help?

For a second course, Trustworthy AI, Joseph added a small classifier that spots requests for graded work and reminds Tassel of the course's AI policy.
It made little difference: with or without it, Tassel passed 52 or 53 of 57 turns in scripted conversations, after a hand check.

![Turns passed in the four setups](figures/setups.png)

The full results, their limits and six recommendations for instructors are in [docs/request-guard-2026-12-13.md](docs/request-guard-2026-12-13.md).
The guard runs only in the tests, not in the app.

## Install and try it

You need your own OpenAI API key (https://platform.openai.com/api-keys). The script asks for it, or the page does if you skip that; either way it stays on your computer.
The chat costs a few cents of API credits per question; setup, checkboxes and uploads cost nothing.

On macOS or Linux, in a terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/Ajblenke/tassel/main/install.sh | sh
```

On Windows, in PowerShell:

```powershell
irm https://raw.githubusercontent.com/Ajblenke/tassel/main/install.ps1 | iex
```

The script puts the app in `data305-course-assistant` in your home folder, installs Python 3.11 or newer through `uv` if needed, and opens http://127.0.0.1:8306/ in your browser.
That page is the write-up. Press **Open Tassel**, then **Try it with synthetic data**: it fills the app with five made-up classes, and you can chat, tick assignments, and upload files.
The **Things to try** list walks through each feature and ticks itself off as you go.
When the assistant wants to save a page or tick an assignment, a dialog asks you first: Approve, Reject (with an optional reason), or Accept all for this chat.
To start it again later, run the script again, or run `.venv/bin/python -m webapp.server` in that folder (`.venv\Scripts\python.exe -m webapp.server` on Windows).
In the default design, the main agent opens the class files itself, so every file change asks you first.
Add `--reader` to try the reader design, where only a read-only helper agent opens the uploads and saves need no approval.

## Who built what

| Area | Built by |
| --- | --- |
| Runtime: the main agent loop, personas, subagents, their permissions and models | Nico |
| Safety and memory: the tool gate, approvals, injection defenses, memory, folder initialization, tests, synthetic data | Joseph |
| The web page: the demo and the install scripts | Nico |
| The web page: the write-up; the terminal app | Joseph |
| The request classifier and guard (Trustworthy AI project) | Joseph |

Joseph has maintained the project alone since 2026-12-22.
The first agent choices, made on 2026-11-24 (Deep Agents as the harness, one chat thread per class, and the researcher and artist as the first helper agents; decisions D13 to D15), are in [docs/memory-design.md](docs/memory-design.md#1-decisions-so-far), and the current ones in [docs/decisions.md](docs/decisions.md).

## Course requirements

The rubric, requirements, and deadlines are in [docs/requirements.md](docs/requirements.md).

## Layout

| Folder | What it holds |
| --- | --- |
| `agent/` | The main agent, its subagents (reader, researcher, artist), the policy table and tool gate, approvals, and the eval runners |
| `intake/` | Filing an upload ("intake"): conversion to Markdown, the checks, and the source level |
| `webapp/` | The local web server, the demo page and the write-up |
| `data/` | The made-up classes with their planted files, the held-out class, and the test questions with expected answers |
| `evals/` | Run files and the eval app |
| `tests/` | The tests, with a scripted fake model, so they need no API key |

This repo is the source of truth for project docs.
[`docs/`](docs/) holds the current rules, design notes, result records, and course requirements.
Start with [docs/decisions.md](docs/decisions.md).

## How we work

First time: `git clone https://github.com/Ajblenke/tassel.git`.
Then install [uv](https://docs.astral.sh/uv/), set up Python (3.11 or newer) and run the tests:

```bash
uv sync
.venv/bin/pytest
```

Since 2026-12-01 we push straight to main, without pull requests, and fix problems in later commits (decision D21).

1. Pull main: `git pull`.
2. Make one small change and run the tests: `.venv/bin/pytest`.
3. Commit with a message that says what changed and why, then push to main.
4. Read the other person's new commits on main, and fix forward if something is wrong.

Research before building each piece, keep each commit to one small piece, and make sure both of us can explain every part.

Keep secrets such as API keys in a local `.env`, which git ignores, and never commit them.
The app's code and folders still use the working name "course assistant", such as `data305-course-assistant`.
