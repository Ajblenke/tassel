# DATA 305 Final Project

Final project for DATA 305, Designing AI Agents, Fall 2026.
Team: Joseph Blenke and Nico Kaplun-Muller.

The working idea is an always on, durable agent that runs in the cloud, comes ready built with tools and sub agents, and keeps working without being prompted.
The idea is still open, and several parts of it are flagged as open questions in [docs/brainstorm.md](docs/brainstorm.md#open-questions).

## Deadlines

| Date | What |
| --- | --- |
| Mon Nov 2, 11:59 PM | Milestone 1: topic submission (10 points) |
| Nov 9, 11, or 13 | Milestone 2: present in the in class design session (40 points); our day is [not assigned yet] |
| Tue Dec 8, 5:00 PM | Final project due |

The rubric and requirements are in [docs/requirements.md](docs/requirements.md).

## Layout

- `docs/brainstorm.md`: the project idea, the tools we plan to use, the architecture, and open questions.
- `docs/research.md`: papers, videos, and docs we are reading, with a note on why each matters.
- `docs/milestone-1.md`: our answers to the Milestone 1 questions.
- `docs/requirements.md`: what the course asks for and how it is graded.

This repo is the source of truth for project docs.
The [original Google Doc](https://docs.google.com/document/d/10VzMDhpFP4fr2XyuiVqsCt7fWjXp7EHbrjqmuyxxtAY/edit) is kept as an archive and is no longer edited.

## How we work

First time: `git clone https://github.com/Ajblenke/data305-final-project.git`.

1. Pull main, then make a branch for your change: `git switch -c your-change`.
2. Commit, push, and open a pull request into main.
3. The other person reviews and merges it.
   GitHub does not enforce this on a free private repo, so it is by agreement.

Keep secrets such as API keys in a local `.env`, which git ignores, and never commit them.
