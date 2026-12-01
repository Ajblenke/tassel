# Contracts between the runtime and safety and memory

Draft by Nico, 2026-11-24, for Joseph to review.
Status: proposal. Nothing here is agreed until both of us approve the pull request.

These are the four interfaces from [Working in parallel](meeting-notes-2026-11-19.md#working-in-parallel).
Each side builds against them with stubs until the other side exists.
A change to an agreed contract is its own pull request that both of us review.

Each section gives: what the contract is for, who makes it and who uses it, a proposed shape, and the questions to settle.
Code shapes are Python so both sides can copy them into stubs.

## 1. Tool call

**What it's for:** a record of one tool call and its result, so the firewall can check it and the tests can replay it.
**Who makes it:** the runtime (the agent asks for the tool).
**Who uses it:** the firewall, the permissions check, logs, and Joseph's tool-call tests.

### Where a tool call can be checked

There are two places, and they see different things:

| Place | What it sees | What it can't see |
| --- | --- | --- |
| The safeagents proxy, between the agent and the OpenAI API (memory-design 8.1) | The model request and the model's tool calls, in OpenAI Chat Completions format | Which of our agents made the call, which student and class, unless we send them (for example in a header) |
| LangChain middleware inside the agent (`wrap_tool_call`) | The tool call, the runtime context (student and class), and the agent name (`lc_agent_name`) | Nothing it needs is missing, but it runs inside our own process |

Proposal: the permissions table (section 4) is enforced in middleware, where agent and class are known.
safeagents stays the outer layer for what it does best: unknown hosts and suspicious calls.

### Proposed shape

LangChain already gives each tool call a `name`, `args`, and `id`.
We add who called it and where.

```python
from typing import Any, Literal, TypedDict


class ToolCallRecord(TypedDict):
    id: str                  # the model's tool call id
    name: str                # tool name, e.g. "write_file", "recall"
    args: dict[str, Any]     # the arguments the model sent
    agent: str               # "main", "researcher", "artist", ...
    student_id: str
    class_id: str
    thread_id: str           # "<student_id>:<class_id>" (agent/main.py)


class ToolResultRecord(TypedDict):
    id: str                  # same id as the call
    status: Literal["ok", "error", "denied", "needs_approval"]
    content: str             # what goes back to the model
    reason: str | None       # why it was denied or needs approval, for logs and the webapp
```

### Questions

- T1. Should safeagents also get `agent` and `class_id` (for example as request headers), or is middleware enough for those checks?
  We have not checked whether safeagents can read custom headers; this is a guess to verify.
- T2. Where are records stored: MongoDB, LangSmith traces, or both?
- T3. Does a `denied` result go back to the model as an error message (current behavior in the main agent pull request), or stop the turn?

## 2. Memory API

**What it's for:** the agent reads facts and proposes new ones without knowing how memory works inside.
**Who makes it:** Joseph (real version); Nico (in-memory stub until then).
**Who uses it:** the main agent and subagents, through tools.

The meeting notes listed `remember(class_id, fact, source)`, `recall(class_id, query)`, and `update_persona(class_id, change)`.
memory-design section 4 says only the fact pipeline writes facts, and only after the student approves.
So this draft renames the two write functions to say what they do: they **propose**, and nothing becomes live until approval.

```python
from typing import Literal, Protocol, TypedDict


class SourceRef(TypedDict):
    path: str                # e.g. "fall-2026/designing-ai-agents/materials/hw3.pdf"
    quote: str               # the exact words the fact came from
    page: int | None


class Fact(TypedDict):       # what recall returns: a subset of the fact record in memory-design 6.1
    id: str
    kind: Literal["deadline", "policy", "definition", "concept", "logistics", "student_trait"]
    subject: str             # e.g. "hw3"
    text: str                # e.g. "Homework 3 is due 2026-12-01 at 23:59."
    source: SourceRef
    authority: int           # tier 1 to 4 (memory-design 7.1)


class Proposal(TypedDict):
    proposal_id: str
    status: Literal["pending_approval", "rejected"]   # never "live" straight away


class Memory(Protocol):
    def recall(self, student_id: str, class_id: str, query: str, k: int = 5) -> list[Fact]: ...

    def propose_fact(self, student_id: str, class_id: str, text: str, source: SourceRef) -> Proposal: ...

    def propose_persona_change(self, student_id: str, class_id: str, change: str, reason: str) -> Proposal: ...
```

### Questions

- M1. Do these names work for you, or keep `remember` and `update_persona`?
- M2. Facts in memory-design 6.1 have `course` but no student.
  The webapp serves many students, so this draft adds `student_id`. Is that right?
- M3. Should agents propose facts at all, or do facts only come from uploaded files through intake?
  A student saying "she moved HW3 to Friday" is tier 3 (memory-design 7.1), so it may need this path.
- M4. Which `Fact` fields does the agent need? This draft leaves out embeddings, strength, and history.
- M5. `propose_persona_change` and the ACE playbook (memory-design 6.6): are they the same path or different?

## 3. Folder layout

**What it's for:** where the runtime finds each class's files and where it may write.
**Who makes it:** Joseph's folder-initialization spec. This section lists only what the runtime reads and writes, so the spec can include it.
**Who uses it:** the runtime (persona, file tools, subagents) and intake.

What the runtime uses today (main agent pull request):

```
<sandbox>/
  fall-2026/
    AGENTS.md                 the semester rules        read by the persona middleware
    designing-ai-agents/
      AGENTS.md               the class persona         read by the persona middleware; agents may not write it
```

What the runtime will need soon (proposal):

```
    designing-ai-agents/
      materials/              uploaded course files     agents read only (intake writes)
      artifacts/              the artist's HTML pages   artist writes
      research/               the researcher's notes    researcher writes
      glossary.md             from the fact pipeline    agents read only
      deadlines.json          from the fact pipeline    agents read only
<app>/skills/artist/          the artist's templates    shipped with the app, read only
```

### Questions

- F1. Is there one sandbox per student (`<sandbox>/<student_id>/fall-2026/...`), or one sandbox per student process?
- F2. **Conflict to settle:** memory-design rules 2 and 4 say every write to a class folder goes on a git branch and merges after approval.
  The main agent today writes files directly (a test writes `notes.md`).
  Options: (a) agent output such as `artifacts/` and `research/` sits outside the git-tracked class repo, so no approval is needed; (b) agent writes go on a branch too, and the student approves them; (c) only some folders need approval.
- F3. Are class IDs slugs like `designing-ai-agents`? The persona middleware only accepts lowercase letters, digits, and hyphens.
- F4. Who creates the semester `AGENTS.md`, and from what?

## 4. Permissions table

**What it's for:** which agent may use which tool. This is the "who reads and writes what" table memory-design section 4 asked for.
**Who makes it:** Nico fills in the agents and tools; Joseph checks it against memory and safety rules.
**Who enforces it:** middleware in the runtime (section 1), with safeagents as the outer layer.

Draft for the agents decided so far (D13 to D15).
"ask" means the student must approve first.

| Tool | Main agent | Researcher | Artist | Notes |
| --- | --- | --- | --- | --- |
| Read class files (`ls`, `read_file`, `glob`, `grep`) | allow | its class's `research/` only | allow | Inside the sandbox only. The researcher can't read `materials/` (D23) |
| Write files in the class folder | see F2 | its class's `research/` only | `artifacts/` only | Path rules in Deep Agents `permissions`, plus a middleware that checks `class_id` (`agent/researcher.py`) |
| Write, edit, or delete any `AGENTS.md` | deny | deny | deny | In place today (main agent pull request) |
| Write `materials/`, `glossary.md`, `deadlines.json` | deny | deny | deny | Only intake and the fact pipeline |
| `recall` | allow | allow | allow | |
| `propose_fact` | allow | deny | deny | Goes to approval either way |
| `propose_persona_change` | allow | deny | deny | Goes to approval |
| Web search and fetch | deny | search only, no fetch | deny | Keeps web text away from the agent that writes; safeagents checks hosts. No fetch tool (D24) |
| Shell (`execute`) | deny | deny | deny | Not needed yet |
| Call subagents (`task`) | allow | deny | deny | |

### Questions

- P1. ~~Deep Agents adds a default `general-purpose` subagent with the main agent's tools. Turn it off, or add it here?~~ Answered 2026-12-01: turned off (D26).
- P2. Should the main agent get web fetch for links the student pastes, or always go through the researcher?
- P3. Anything memory or safety needs that is missing from this table?

## How we agree

1. Joseph comments on this pull request, answering or changing the questions above.
2. We update this file until we both approve.
3. Agreed items move into the decisions table in `memory-design.md` with the date, and the stubs follow.
