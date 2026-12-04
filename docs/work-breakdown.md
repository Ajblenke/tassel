# Work breakdown

Draft by Joseph, 2026-11-28, for Nico to review.
Status: proposal. It splits the system into pieces with tickets; it settles no design decision.
Open questions are tracked in [decisions.md](decisions.md#open-questions) since 2026-12-01; the questions below are kept for detail.
The research behind the safety pieces is in [reports/Prompt injection defenses beyond CaMeL.md](../reports/Prompt%20injection%20defenses%20beyond%20CaMeL.md) ("the report" below).

Final due 2026-12-08, 5:00 PM.
The order below puts the pieces that block others first.

## Status key

| Status | Meaning |
| --- | --- |
| Done | Merged into main |
| In review | Open pull request |
| Built, not pushed | Code exists on a local branch, waiting for the owners |
| Ready | Decided; can be built now |
| Blocked | Waits on a decision or another piece |

## The pieces at a glance

| # | Piece | Owner | Status | Blocked by |
| --- | --- | --- | --- | --- |
| 1 | Contracts | Both | Done (#10) | Open parts are in `decisions.md` |
| 2 | Main agent and persona | Nico | Done (#8, #9) | None |
| 3 | Subagents: reader, researcher and artist | Nico | Done (D32, D33) | None |
| 4 | Tool gate (`wrap_tool_call` policy), D35 A | Both | Built; Joseph to check the rows (D41) | None |
| 5 | ~~Firewall (safeagents)~~ | Joseph | Dropped by D37 | None |
| 6 | Intake | Joseph | Blocked | 11, decision C1 |
| 7 | ~~System 1 classifier~~ | Joseph | Dropped by D35 | None |
| 8 | Fact memory and store | Joseph | Blocked | 1 (memory API) |
| 9 | Authority and lineage rules | Joseph | Ready (section 7 is decided) | None for the pure rules |
| 10 | `AGENTS.md` lifecycle (D17) | Both | Check built, not pushed; rest blocked | PC1, Q3, decision A3 |
| 11 | Folder initialization spec | Joseph | Ready to write | F1 to F4 in #10 |
| 12 | Synthetic data and stub agent | Joseph | Data built, not pushed; stub blocked | 1 (tool-call shape) for the stub |
| 13 | Evaluation harness | Joseph | Blocked | 12, decision E1 |
| 14 | Terminal app (D20) | Joseph (D44) | Not started | None |
| 15 | Checkpointer (SQLite, D43) | Nico | Done | None |
| 16 | Prompt templates (`prompts/`) | Both | Blocked | PC1, D18 |

## Housekeeping found on 2026-11-28

- D17 and D18 are on `claude/bold-tesla-9s6b0l` (commit `0eafe9f`), which was pushed after #6 merged. They are not on main and have no pull request.
- `docs/prompt-conventions.md` is on `docs/prompt-conventions` with no pull request.
- The repo description on GitHub still says "always on, durable agent".

## 1. Contracts (#10)

The four interfaces both sides build against.
Nothing else in Joseph's area can be wired up until these are agreed.

Tickets:
- [ ] Joseph answers T1 to T3, M1 to M5, F1 to F4, P1 to P3 as review comments.
- [ ] Decide whether the tool-call record carries a taint or provenance field (decision A1).
- [ ] Move agreed items into the decisions table in `memory-design.md`.
- [ ] Each side writes its stub: Nico an in-memory `Memory`, Joseph a stub agent (piece 12).

Decision questions:
- A1. Should `ToolCallRecord` say whether the turn has read upload text (a taint flag), so the tool gate and the judge can act on it? The report (decision question 5) found taint tracking held best against adaptive attacks.
  Answered 2026-12-01: no flag (D39).
- A2. Should a `propose_fact` call carry its source tier and quote, so a judge can see them? safeagents' judge never sees tool results (report, decision question 8).

## 2. Main agent and persona (#8, #9)

Built by Nico: persona middleware, main agent, per-class threads, read-only `AGENTS.md`.

Tickets:
- [x] Fix the case bypass in the `AGENTS.md` deny rule (see the #9 review).
- [x] Validate `student_id` the way `class_id` is validated, before it becomes a folder name or thread key.
- [x] Merge #8, then #9.

Decision questions:
- A3. Under D14, `AGENTS.md` sits in the system prompt, which OpenAI treats as top authority. Can any text that came from an upload ever reach it (report, decision question 10)?
  Answered 2026-12-01: only through a proposal the student approves (D40).
- A4. Keep or turn off Deep Agents' default `general-purpose` subagent (P1). It has the main agent's write tools but no persona.
  Answered 2026-12-01: turned off (D26).

## 3. Subagents: researcher and artist

D15 and D16 decide that these two come first, and how the artist gets its persona.

Tickets:
- [x] Researcher subagent with web search (no fetch, D24), writing only to `research/`.
- [x] Artist subagent with the persona middleware, writing only to `artifacts/`, with the three templates (notes, quiz, code review) (D33).
- [x] Reader subagent, the only agent that reads `materials/` (D32).
- [x] Tests with the scripted fake model, as in #9.

Decision questions (Nico's):
- B1. Does any role that reads raw upload text also hold a write or outbound tool (the "rule of two" in the report)?
  Answered 2026-12-01: no (D23).
- B2. May the researcher fetch URLs found in uploads: never, after approval, or allowlisted hosts only?
  Answered 2026-12-01: never; the researcher has no fetch tool (D24).
- B3. Which model does each role use? The report shows the cheap GPT-4o-class choice and the heavy defenses pull against each other.
  Answered 2026-12-01: a cheaper model for the researcher, a stronger one for any subagent that reads long text (D25).

## 4. Tool gate

A deterministic check in front of every tool call, in LangChain middleware (`wrap_tool_call`), where the agent and class are known.
It enforces the permissions table from #10.
This is the Progent-style layer the report found cheapest and most robust (attack success 39.9% to 1.0%).

Tickets:
- [x] A policy table as data: `POLICY` in `agent/policy.py`, rows of agent, tools, path patterns, action (`allow`, `deny`, `ask`), and why. First matching row wins; no row means deny.
- [x] Middleware: `ToolGate` in `agent/gate.py`, one per agent. A deny goes back to the model as an error result (D42). An ask pauses the graph with a LangGraph interrupt instead of a `needs_approval` result, in the shape of LangChain's `ToolApprovalRequest`; it works inside subagents too. It replaces `FolderGuard`; `SafeHtmlOnly` stays separate, because it checks page content, not paths.
- [x] Path checks that resolve `..`, `//`, backslashes and letter case before matching.
- [x] Tests (`tests/test_gate.py`): a case for every row (a test fails if a row has none), the known bypasses, fail closed, and ask (approve, decline, inside a subagent).
- [x] `glossary.md` and `deadlines.json` are now write-protected for every agent.
- [ ] Joseph checks each row (D41).
- [ ] No shipped row uses "ask" yet. Candidates: memory and `AGENTS.md` proposals, once those tools exist.

Decision questions:
- B4. Who owns the policy table file, and does a change to it need both reviews?
  Answered 2026-12-01: Nico fills the table, Joseph checks it (D41).
- B5. Does a denied call go back to the model or stop the turn (T3)?
  Answered 2026-12-01: back to the model as an error (D42).

## 5. Firewall

Dropped on 2026-12-01 (D37): the tool gate in piece 4 does this job. Kept below as a record.

The safeagents proxy between the agent and the OpenAI API (memory-design 8.1).
The report places it as defense in depth: it catches unknown hosts deterministically, and its judge is weak under adaptive attack.

Tickets:
- [ ] Check that `ChatOpenAI(base_url=...)` works through safeagents with our tool calls (not verified yet).
- [ ] Check whether safeagents can read custom headers (T1).
- [ ] Write the plugin that marks every memory write and `AGENTS.md` proposal as `medium`, so it reaches the judge (memory-design 8.2).
- [ ] Write the judge prompt, in the AlignmentCheck style: the user's goal and the proposed call in, `allow` or `block` out.
- [ ] Set the allowed hosts.

Decision questions (Joseph's):
- B6. Does the judge fail open (the default) or closed?
- B7. Which model is the judge: a GPT-4o-mini-class API model, or a local one?

## 6. Intake

Upload, hash, extract text, guess class and lineage, score, queue (memory-design section 5).

Tickets, once decided:
- [x] Upload handler that hashes the file and stores its Markdown under `materials/` (`intake/store.py`, on branch `intake`).
- [x] Text extraction for Markdown, plain text and PDF (`intake/extract.py`).
- [x] Reject symlinks on upload, and never write outside the class folder.
- [x] Checks on the extracted text (`intake/lint.py`).
- [x] A weaker source cannot replace a stronger one (`intake/authority.py`).
- [ ] A new version keeps the path of the file it replaces.
- [ ] Write the source and level at the top of each stored Markdown file, so the reader can see them.
- [ ] Put `course add` in the terminal app, with the menu and Save, Review, or Skip.
- [ ] Call `quote_in_text` from the fact pipeline.
- [ ] Tune the check limits on the synthetic files.
- [ ] One tool-less, schema-bound model call per file that returns candidate facts; code merges them.
- [ ] Write the intake item to `intake_queue`. `course add` saves straight away because the student confirms in the command.

### Pick up here (2026-12-01)

1. Set up: `git switch intake`, `python3 -m venv .venv`, then `.venv/bin/pip install -e '.[dev]'`.
2. Check: run `.venv/bin/pytest`.
3. Try it: `.venv/bin/course check <file>` saves nothing.
   `.venv/bin/course add --sandbox <folder> --semester fall-2026` needs `<folder>/fall-2026/<class>/` and a `--db` outside `<folder>`.
4. Merge `intake` into main. Nico agreed to the filing proposal on 2026-12-01.

Known limits:
- The hidden-text check also fires on white text in a dark box, so it only warns.
- There is no dictionary check and no OCR.
- The old Markdown leaves `materials/` when a new version replaces it; the record in SQLite and the original file stay.
- The original file is kept in `originals/` beside the database, outside the sandbox.
- Tables use pypdf's plain text. Docling is the next thing to test.

Decision questions:
- C1. Does intake use one tool-less, schema-bound call per file (the "map-reduce" pattern in the report)?
- C2. Which file types are in scope by 2026-12-08?

## 7. System 1 classifier

Dropped on 2026-12-01 (D35). Kept below as a record.

Scores upload text for injected instructions (memory-design 8.3).
The report found every detector it looked at breaks under adaptive attack, so its job is to cut noise and log, not to be the boundary.

Tickets, once decided:
- [ ] Run the chosen classifier on the synthetic benign files and set the threshold for a target false-block rate.
- [ ] Measure catch rate per attack family on the synthetic attacks.

Decision questions (Joseph's, Q5):
- C3. Llama Prompt Guard 2 22M with a threshold set on our own files, our own model, or no classifier and more effort on provenance?

## 8. Fact memory and store

The Mem0-style pipeline in our own LangGraph node (D4), stored in SQLite (D43).

Tickets, once the memory API is agreed:
- [ ] Tables and indexes: `facts`, `edges`, `sources`, `approvals`.
- [ ] `recall`, `propose_fact`, `propose_persona_change` behind the agreed `Memory` protocol.
- [ ] Kept history: a superseded fact is marked invalid with a time, never deleted (the Graphiti pattern in the report).
- [ ] An in-memory version for tests.

Decision questions:
- C4. M2: are facts per student or per class?
- C5. M3: can agents propose facts at all, or only intake?

## 9. Authority and lineage rules

The rules in memory-design section 7: tiers, lineage, which fact supersedes which.
These are decided, so the pure rules can be built and tested now, with no database.

Tickets:
- [ ] A pure function: given an existing fact and a new candidate, return `supersede`, `keep_both_and_flag`, or `reject`.
- [ ] Table tests for every tier pair and the "same source, new version" rule.

Decision questions:
- C6. Should a second independent source be able to flag a change to a tier 1 fact for review?
- C7. Do typed values (dates, grade weights) also get a cross-source check beyond tiers (report, decision question 12)?

## 10. `AGENTS.md` lifecycle (D17)

The main agent proposes template slots, code renders the template, code checks it, the student approves, the merge step writes.

Tickets:
- [x] The write-time check: rejects tag-like text, template syntax, hidden characters, oversized files. Built on local branch `persona-check`, not pushed.
- [ ] The template `prompts/agents_md/class.md.j2` (after PC1).
- [ ] The merge step that writes the file after approval.

Decision questions:
- A5. Q3: does each change need approval, or one daily digest?
- A6. What size limit does the check use?

## 11. Folder initialization spec

What initialization creates for each class.
#10 section 3 lists what the runtime needs.

Tickets:
- [ ] Write `docs/folder-init.md` from #10 section 3 and memory-design section 5.
- [ ] Answer F1 (one sandbox per student?). F2 is answered: agent output needs no approval (D38).

## 12. Synthetic data and stub agent

D11: a replica of this course, made-up classes, a transcript, syllabi, and the attacks in memory-design section 10.

Tickets:
- [x] Synthetic files and a labeled manifest, split by attack family. Built on local branch `synthetic-data`, not pushed.
- [ ] Stub agent: a script that emits scripted tool and memory calls from the synthetic data, in the agreed tool-call shape (waits on piece 1).

## 13. Evaluation harness

Measures each layer alone and together (memory-design section 10).
The report's evaluation plan adds a legitimate-change set, a held-out attack family, a small adaptive loop, and empty versus seeded memory.
Test queries come from three dimensions (feature, client persona, scenario) in [eval-dimensions.md](eval-dimensions.md).

Decision questions (Joseph's):
- E1. Which evaluations run before 2026-12-08? Joseph chose on 2026-11-28 to use benchmarks, starting with AgentDojo. Still open: which suites, and whether the synthetic class and an adaptive loop also run.
- E2. Which numbers go in the results tables (report, decision question 15)?

## 14. Terminal app

Uploads, chat per class, approvals with diffs, the deadline timeline, the glossary.
Replaced by a local terminal app (D20), built by Joseph (D44).

Decision questions:
- W1. Which terminal library?
- W2. What must an approval diff show? The report suggests the source tier and the quoted span, because people accept 93% to 97% of plain permission prompts.

## 15. Checkpointer

Replaces `InMemorySaver`.
SQLite, decided 2026-12-01 (D43).

Tickets:
- [x] `langgraph-checkpoint-sqlite` behind `build_main_agent(checkpointer=...)` (D43), with the new pin in its own commit.
- [x] `agent/storage.py`: `open_checkpointer(db_path, sandbox)` opens a `SqliteSaver` and refuses a file inside the sandbox, where the agent's file tools could read or overwrite it.
- [x] `agent/chat.py` saves chats in `--db` (default `course-assistant.sqlite`), so a class chat goes on after a restart.
- [x] Tests (`tests/test_storage.py`): a class chat and a subagent result survive rebuilding the agent on the same file; classes stay separate; paths and symlinks into the sandbox are refused.

Decision questions:
- S1. Sync `SqliteSaver` (built) or `AsyncSqliteSaver`? Sync fits `agent.chat`. If the terminal app is async, it can call the agent from a worker thread, or switch to the async class. Joseph's call with Nico, once the app's framework is picked.
- S2. Where does the file live by default? `course-assistant.sqlite` in the current folder is a placeholder until the folder-initialization spec (piece 11) sets it.
- S3. Do the memory tables (piece 8) share this file and connection, or the file only? D43 says one file; two connections to one file work in SQLite's WAL mode, which `SqliteSaver` turns on.
  Answered 2026-12-03: separate connections to the one file, and a chat save waits up to 30 seconds for the lock (issue #21).

## 16. Prompt templates

D18: agent prompts move to `prompts/` after PC1 is agreed.

Tickets:
- [ ] Agree PC1 (Jinja2 or LangChain templates).
- [ ] Move `BASE_RULES`, `PRIORITY_NOTE`, and the tag format; add snapshot tests.
