# DATA 305 Final Project

Final project for DATA 305, Designing AI Agents, Fall 2026.
Team: Joseph Blenke and Nico Kaplun-Muller.

We are building a course assistant for students: a local web page (with a terminal app as a fallback) with one main agent that switches persona for each class and calls a set of subagents.
The student uploads a transcript and their syllabi; the agent sets up a folder for each class and keeps a long-term memory of each one.
It runs on the student's computer, its file tools stay inside a sandbox folder, and it is built to resist prompt injection and false facts in course files.
It helps a student study; it does not complete graded work for them.

The current rules and open questions are in [docs/decisions.md](docs/decisions.md).

## Install and try it

You need your own OpenAI API key (https://platform.openai.com/api-keys). The script asks for it, or the page does if you skip that; either way it stays on your computer.
The chat costs a few cents of API credits per question; setup, checkboxes and uploads cost nothing.

On macOS or Linux, in a terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/Ajblenke/data305-final-project/main/install.sh | sh
```

On Windows, in PowerShell:

```powershell
irm https://raw.githubusercontent.com/Ajblenke/data305-final-project/main/install.ps1 | iex
```

The script puts the app in `data305-course-assistant` in your home folder, installs Python 3.11 or newer through `uv` if needed, and opens http://127.0.0.1:8306/ in your browser.
Press **Try it**, then **Try it with synthetic data**: it fills the app with five made-up classes, and you can chat, tick assignments, and upload files.
To start it again later, run the script again, or run `.venv/bin/python -m webapp.server` in that folder (`.venv\Scripts\python.exe -m webapp.server` on Windows).

## Who owns what

| Area | Owner |
| --- | --- |
| Runtime: the main agent loop, personas, subagents, their permissions and models | Nico |
| Safety and memory: the firewall, injection defenses, long-term memory, folder initialization, tests, synthetic data | Joseph |
| The web page (D20): the demo and the install scripts | Nico (D44) |
| The web page: the write-up; the terminal app | Joseph (D44) |

Nico is deciding the agent architecture; the first decisions (D13 to D15, 2026-11-24) are in [docs/memory-design.md](docs/memory-design.md#1-decisions-so-far).
Until it lands, each side builds against agreed interfaces and stubs (see [Working in parallel](docs/meeting-notes-2026-11-19.md#working-in-parallel)).

## Deadlines

| Date | What |
| --- | --- |
| Mon Nov 2, 11:59 PM | Milestone 1: topic submission (10 points) |
| Nov 9, 11, or 13 | Milestone 2: present in the in class design session (40 points) |
| Tue Dec 8, 5:00 PM | Final project due |

The rubric and requirements are in [docs/requirements.md](docs/requirements.md).

## Layout

- `docs/decisions.md`: the current rules and the open questions.
- `docs/meeting-notes-2026-11-19.md`: the product, user flow, roles, and open questions.
- `docs/memory-design.md`: how memory, provenance, and the safety layers work.
- `docs/research.md`: papers, videos, and docs we are reading, with what we found.
- `docs/requirements.md`: what the course asks for and how it is graded.

This repo is the source of truth for project docs.
The [original Google Doc](https://docs.google.com/document/d/10VzMDhpFP4fr2XyuiVqsCt7fWjXp7EHbrjqmuyxxtAY/edit) is kept as an archive and is no longer edited.

## How we work

First time: `git clone https://github.com/Ajblenke/data305-final-project.git`.
Then set up Python (3.11 or newer) and run the tests:

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest
```

Since 2026-12-01 we push straight to main, without pull requests, and fix problems in later commits (D21).

1. Pull main: `git pull`.
2. Make one small change and run the tests: `.venv/bin/pytest`.
3. Commit with a message that says what changed and why, then push to main.
4. Read the other person's new commits on main, and fix forward if something is wrong.

Research before building each piece, keep each commit to one small piece, and make sure both of us can explain every part.

Keep secrets such as API keys in a local `.env`, which git ignores, and never commit them.
