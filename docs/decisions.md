# Decisions

The current rules for the project, and the questions that are still open.
This page wins over every older file.
The history and the full reasons are in the frozen table in [memory-design.md](memory-design.md#1-decisions-so-far); an ID in brackets points to its row.

## How to use this page

1. Before you propose a design, read this page.
2. Name a decision by what it says, in plain words.
   An ID such as D35 goes in brackets after the words, never on its own.
3. To raise a question, add it to [Open questions](#open-questions) under a plain name, with an owner.
4. When the owner decides, replace the question with one line under [Current rules](#current-rules), with the date.
   A choice that affects both owners needs a yes from both.
5. When a choice changes, edit its line.
   Git keeps the old text.
6. List a choice here only if it is hard to undo, affects both owners, or affects safety.
   The owner of the code makes the other choices and explains them in the commit message.

New decisions get no ID.

## Current rules

### Product

| Topic | Rule | History |
| --- | --- | --- |
| Interface | A terminal app, not a webapp | (D20) |
| Who builds it | Joseph builds the terminal app; Nico keeps the runtime that it drives | (D44) |
| Where it runs | On the student's computer | 2026-12-01, with local SQLite |
| Setup | The student uploads a transcript, then all syllabi | (D2) |
| Intake | Files enter only when the student uploads them. Nothing scans folders or runs in the background | (D9) |
| Filing | An upload is converted to Markdown once and checked by code. An agent is called only when a check cannot decide. The original is kept as evidence, outside the sandbox. Both | 2026-12-01 |
| Scope for 2026-12-08 | Upload intake, facts and glossary, topic graph and relevance, persona switch | (D7) |
| Blackboard | Not used | (D1) |
| Test data | Synthetic | (D11) |
| Course research | The DATA 405 project tests this same memory system | (D8) |

### Data and keys

| Topic | Rule | History |
| --- | --- | --- |
| Storage | One local SQLite file for checkpoints, facts, links, sources, and approvals. The file is outside the sandbox. MongoDB Atlas is not used | (D43, replaces D3) |
| Identity | `student_id` and `class_id` are separate fields, and each person has one student record | (D19) |
| API keys | Each user brings their own key, in a local `.env` | (D30) |
| Model choice | Any provider, chosen by a `provider:model` string | (D31) |
| LangSmith | Not used | (D28) |
| Audit log | Never edited. Joseph's notes go in `annotations.jsonl` | (D27) |
| Log upload | Off until the student says yes | (D29) |
| Who sees logs | The student reads their own activity log. Only Joseph and Nico see audits | (D34) |

### Agents

| Topic | Rule | History |
| --- | --- | --- |
| Harness | Deep Agents, with no default general-purpose subagent | (D13, D26) |
| Persona | One thread per class. The class `AGENTS.md` wins over the semester `AGENTS.md`. The artist gets the class persona by code | (D14, D16) |
| Chat key | Each chat is keyed by student, semester, and class (`<student_id>:<semester>:<class_id>`), so a class ID used in two semesters gets two chats. Chats saved under the old key no longer load. Joseph; Nico to confirm | 2026-12-01 |
| Subagents | Reader, researcher, artist. Another one waits for a test that shows the need | (D15, D32) |
| Reader | The only agent that opens uploads. It has read tools only and returns short extracts | (D32) |
| Researcher | Web search through DuckDuckGo only. It opens no URL and writes only in `research/` | (D22, D23, D24) |
| Artist | One HTML page per task, with no scripts and no remote loads | (D33) |
| Agent output | Written directly, with no approval. Memory and `AGENTS.md` are the exception | (D38) |
| Models | A strong model for the main agent and the artist, a small one for the reader and the researcher. For now every agent uses `gpt-5.6-luna`, set in `agent/chat.py`; `gpt-4o` is not used. Joseph | (D25); defaults changed 2026-12-01 |
| Prompts | They move to `prompts/` after the template tool is agreed | (D18) |
| What every call carries | The base rules and the `AGENTS.md` files only: persona and how to teach. Course facts, deadlines included, are looked up when needed and come back with their source, page, and level. `AGENTS.md` gets no generated deadline block (replaces memory-design 6.5, part 3). Joseph; Nico to confirm | 2026-12-01 |
| Subagent defaults | Every subagent gets an explicit tool list and its own tool gate. Deep Agents still adds its file tools, and the gate limits them. Nico | 2026-12-01, issue #11 |

### Safety

| Topic | Rule | History |
| --- | --- | --- |
| Tool gate | Code checks every tool call against a policy table, then allows it, denies it, or asks the student. Each agent has its own gate. A call that no row covers is denied. The table is `agent/policy.py` | (D35, layer A); built 2026-12-01 |
| Write approval | The student approves every memory write and every `AGENTS.md` write, and sees a diff with the source tier and quote | (D35, layer B) |
| Provenance | Each fact keeps its source. A weak source cannot replace a fact from a stronger source | (D35, layer C) |
| What a source level does | It only ranks facts, such as dates. No upload, at any level, changes what the agent may do, such as help with graded work. Joseph | 2026-12-01 |
| Who sets a source level | Code, from how the file entered: a syllabus added by `course setup` is professor level (setup runs once per class; replacing that syllabus is a separate command that shows every changed date first and is recorded), any other upload is unknown. The student may mark a file as notes (`course add --notes`), because that only takes power away: notes never replace other files and rank below every other file. There is no course material level. The student no longer picks a level. Joseph. Not built yet; until then the student picks | 2026-12-01 |
| Replacing an upload | The student is asked and decides. A file from a weaker source cannot replace one from a stronger source, and the student's notes and other files never replace each other. The student may correct the source. Joseph | 2026-12-01 |
| New version of an upload | It keeps the path of the file it replaces. Joseph. Not built yet | 2026-12-01 |
| Policy table | Nico fills in the agents and tools, and Joseph checks each row | (D41) |
| Denied tool call | The model gets an error result, and the turn continues | (D42) |
| Upload text and the tool-call record | No flag says that a turn read upload text | (D39) |
| Upload text and `AGENTS.md` | It reaches `AGENTS.md` only through a proposal that the student approves | (D40) |
| Not built | No classifier and no safeagents proxy | (D35, D37) |
| Sentiment analysis | Not in the app: an attacker can rewrite text to be neutral. Joseph | 2026-12-01 |
| `AGENTS.md` files for classes | The main agent proposes fields, code fills a template and checks it, and the merge step writes the file. No agent writes it | (D17) |
| Evaluation | AgentDojo in three settings: no defenses, the runtime's own layers, and all layers | (D36) |
| Fact memory | Our own LangGraph node that copies the Mem0 pattern | (D4) |

### Process

| Topic | Rule | History |
| --- | --- | --- |
| Git | Run the tests, then push to main with no pull request | (D21) |
| Decisions | This page holds the current rules. The old table is frozen | 2026-12-01 |

## Open questions

| Question | Owner | Blocks | Old IDs |
| --- | --- | --- | --- |
| **Approval batches:** one approval per change, or one for a batch? Do persona and playbook changes use the same path? Section 7.1 of `memory-design.md` lets some facts update before approval; does write approval replace that? | Both | Write approval | Q3, A5, M5 |
| **Facts:** may agents propose facts, or only intake? Is a fact stored per student? Which names and fields does the memory API use? | Both | Fact memory | M1 to M4, C4, C5 |
| **Tool-call record:** is the audit log a JSON Lines file beside SQLite? Does a record carry the fact's source? | Both | Tool gate, audit log | PR1 (log part), T2, A2 |
| **Permissions:** is anything that memory or safety needs missing from the table? | Joseph | Tool gate | P3 |
| **Sandbox:** are folder limits and no shell enough on the student's computer, or is a container needed? One sandbox per student or per install? Who makes the semester `AGENTS.md`? | Both | Folder initialization | PR1 (sandbox part), D10, F1, F3, F4 |
| **Terminal app:** which library, and sync or async SQLite? | Joseph, with Nico | Terminal app | W1, W2, S1 |
| **Commands and skills (proposal by Joseph, 2026-12-01):** build the features as commands in the harness, and share them as skills that other harnesses can install (`npx skills`)? Which safety rules hold in a harness that lacks our tool gate? | Both | Terminal app | None |
| **After an upload (proposal by Joseph, 2026-12-01):** offer a short menu of assignments and topics instead of a list of facts? How does the student still approve each memory write? | Both | Write approval | None |
| **Approval prompt:** the tool gate's "ask" pauses the turn with LangChain's `ToolApprovalRequest` (`type`, `tool_call_id`, `name`, `args`, `description`), and takes `approve`, or `reject` with a message. Does the terminal app use this shape, also for memory and `AGENTS.md` proposals? Proposal by Nico, 2026-12-01 | Both | Terminal app, write approval | W2 |
| **SQLite file:** where is it by default, and do the memory tables share its connection? | Both | Fact memory | S2, S3 |
| **Intake:** which file types, and one model call per file? Are private Google Docs and Notion pages supported? | Joseph | Intake | C1, C2, Q4 |
| **Evaluation:** which AgentDojo suites and which numbers? Does the synthetic class also run? Which providers? | Joseph; both for providers | Evaluation | E1, E2, Q8 |
| **Persona size:** what size limit applies to `AGENTS.md`? | Both | `AGENTS.md` merge | A6 |
| **Web links:** may the main agent open a link that the student pastes? | Nico | None | P2 |
| **Fact checks:** may a second source flag a change to a strong fact? Do dates and weights get an extra check? | Joseph | None | C6, C7 |
| **Template tool:** Jinja2 or LangChain templates? | Both | Prompt move | PC1 |
| **Log upload:** which fields, and which server? | Both | None | Q7 |
