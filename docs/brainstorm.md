# Brainstorm

Carried over from the Google Doc on 2026-10-26.
Nico's three open comments from the Doc are listed under Open questions, tied to the text they were on.

## Key words

Always on agent, durable agent, LangChain, system prompts, harness.

## Project idea

For the final project we would like to develop an always on, durable agent that we can personalize for a class or for personal use.
Instead of the user having to reprompt the context, the agent would receive a prompt and come "ready built" with tool calls and sub agents.
This automates the work of user tool calling and supervision.
It will allow the existence of the agent to be durable.

The purpose of this project is to attempt to build an agent that runs in the cloud and keeps working efficiently even without being prompted or directly called upon.

Still undecided: whether the agent works as a kind of muse, Grok style bot, or personal assistant, or whether it is more localized.

The project will also include defenses against red teaming, prompt injection, and PII leakage, as well as features for telemetry collection and docking.
("Docking" is the Doc's word; confirm what we meant.)

## What we will use

- Better system prompts to resist red teaming and prompt injection.
- A system one model to prevent PII leakage ([Laya](https://huggingface.co/convaiinnovations/laya)).
  It will have to be trained with synthetic data.
- LangChain for collecting telemetry.
- "PI durable potentially" (the Doc's wording; confirm whether this means the pi harness).
- Compaction and context management, still to research.
- Docker to give the agent its own VM where it can run commands.

## Architecture

An interface where we prompt a specific agent that has access to a VM in Docker, so it can create its own files and use a computer without asking the user for permission.
The agent takes action on behalf of the user without their input.

The LangChain library will let us capture logs and tool calls, so the agent captures its own information and sends it back to itself.
This could then lead to a self improvement loop through set routines, if it turns out to be possible.

## Open questions

1. **"Ready built" with tool calls and sub agents.**
   Nico: "revise".
2. **The empty line right after the purpose paragraph.**
   Nico, addressed to Joseph: "check this".
   Possibly something is missing there.
3. **Capturing logs and tool calls and feeding them back for self improvement.**
   Nico: "need to see how possible this is".
4. **Muse or assistant, or localized.**
   Undecided in the Doc.
