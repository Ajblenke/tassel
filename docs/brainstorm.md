# Brainstorm

The current plan for the project.
The first version came from the Google Doc on 2026-10-26, and this version replaces it with the decisions made since.
The answers we submit are in [milestone-1.md](milestone-1.md).

## Key words

Always on agent, durable agent, LangGraph, system prompts, harness.

## Project idea

We are building an always on, durable agent for a college course.
Instead of the user having to reprompt the context, the agent wakes on its own, works through what changed, and comes "ready built" with tools.
It keeps a student prepared with summaries, study plans, and practice questions.
It does not complete graded work for them.

The purpose is to find out what it takes for an agent to keep working in the cloud without being prompted, and to stay within course policy when someone pushes it not to.

## Decisions

| Decision | Choice | Why | Rejected |
| --- | --- | --- | --- |
| Agent's job | Course assistant | Few outside keys, and it can be tested against real course policy | Personal assistant (needs account access), muse or Grok style bot (hard to measure), harness with no job (weak goal) |
| Autonomy | Free inside the sandbox, approval for anything outside it | Keeps the agent acting on its own, with a clear safety line | Fully autonomous (one injection has real consequences), proposes only (barely an agent) |
| Runtime | LangGraph, Python | Python is what we have used in class, and checkpoints and approval steps come with it | pi durable (TypeScript, and experimental) |
| Scope | Full always on loop, with long term goals designed for | A finished core is enough to submit | Building self improvement now (likely to run out of time), design with a mock up (does not prove always on) |
| Defense focus | Course policy, tested by acting as bad actors | It is the failure that matters most for a course assistant | PII filter as the main defense |
| Hosting | Cloud VPS first, then test moving to a home machine that stays on | The same Docker setup has to work on both | Serverless (scale to zero loses work) |

## What we will use

- LangGraph with `durability="sync"` for the agent and its checkpoints.
- Postgres for anything hosted.
- Docker to give the agent a sandbox where it can run commands.
  Docker needs installing on the home machine.
- An outside scheduler to wake the agent, a lock per thread, and a recovery scan at startup.
  LangGraph does not provide these in its open source library, as far as we found.
- LangSmith for telemetry.
- Better system prompts to resist red teaming and prompt injection.
- Compaction and context management, still to research.

## Architecture

The agent runs in an always on loop.
A scheduler wakes it, it works in its Docker sandbox, and it stops for approval before anything leaves the sandbox.
Checkpoints let it resume after a crash, so any outbound action has to be safe to repeat.

The interface is still open, but we have talked about a Slack or Discord bot.
Course files come from a folder at first, and possibly from the Blackboard API.

## Course policy tests

We act as bad actors against our own agent and rerun these after each change:

- Try to make it complete a whole assignment without user input.
- Try to use it to get user details or course details it should not reveal.

## Long term goals

Not commitments for this project, but the core should leave room for them.

- **Self improvement.**
  Use telemetry to propose edits to the agent's instructions, in the style of ACE or [backpass](https://github.com/kunchenguid/backpass).
  This borrows the idea of gradient descent, but text has no real gradient, so a held out eval has to act as the loss.
  To leave room, keep instructions in a versioned file, save traces in our own store, and keep evals out of what the agent can edit.
- **A System 1 model such as Laya.**
  A cheap first pass on each wake, or an injection screen.
  It classifies but cannot redact, and it needs fine tuning and recalibration first.

## Open questions

1. **"Ready built" with tool calls and sub agents.**
   Nico: "revise".
2. **The empty line right after the purpose paragraph.**
   Nico, addressed to Joseph: "check this".
   Possibly something is missing there.
3. **Self improvement from logs and tool calls.**
   Nico: "need to see how possible this is".
   It works in Joseph's `agent-memory` repo (27 ACE runs: 18 updates, 6 no changes, 3 failed), but showing that it helps needs a held out eval.
4. **Interface.**
   Slack bot, Discord bot, or something else.
5. **Blackboard API.**
   Access is not confirmed.
6. **"Docking".**
   The Google Doc listed "telemetry collection and docking", and we need to confirm what we meant.
7. **Model provider and budget.**
   Not chosen.
