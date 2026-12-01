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
| Where it runs | On the student's computer | 2026-12-01, with local SQLite |
| Setup | The student uploads a transcript, then all syllabi | (D2) |
| Intake | Files enter only when the student uploads them. Nothing scans folders or runs in the background | (D9) |
| Scope for 2026-12-08 | Upload intake, facts and glossary, topic graph and relevance, persona switch | (D7) |
| Blackboard | Not used | (D1) |
| Test data | Synthetic | (D11) |
| Course research | The DATA 405 project tests this same memory system | (D8) |

### Data and keys

| Topic | Rule | History |
| --- | --- | --- |
| Storage | One local SQLite file for checkpoints, facts, links, sources, and approvals. MongoDB Atlas is not used | 2026-12-01, replaces (D3) |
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
| Subagents | Reader, researcher, artist. Another one waits for a test that shows the need | (D15, D32) |
| Reader | The only agent that opens uploads. It has read tools only and returns short extracts | (D32) |
| Researcher | Web search through DuckDuckGo only. It opens no URL and writes only in `research/` | (D22, D23, D24) |
| Artist | One HTML page per task, with no scripts and no remote loads | (D33) |
| Agent output | Written directly, with no approval. Memory and `AGENTS.md` are the exception | (D38) |
| Models | A strong model for the main agent and the artist, a small one for the reader and the researcher | (D25) |
| Prompts | They move to `prompts/` after the template tool is agreed | (D18) |

### Safety

| Topic | Rule | History |
| --- | --- | --- |
| Tool gate | Code checks every tool call against a policy table, then allows it, denies it, or asks the student | (D35, layer A) |
| Write approval | The student approves every memory write and every `AGENTS.md` write, and sees a diff with the source tier and quote | (D35, layer B) |
| Provenance | Each fact keeps its source. A weak source cannot replace a fact from a stronger source | (D35, layer C) |
| Denied tool call | The model gets an error result, and the turn continues | 2026-12-01 |
| Not built | No classifier and no safeagents proxy | (D35, D37) |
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
| **Tool-call record:** is the audit log a JSON Lines file beside SQLite? Does a record say that the turn saw upload text, or carry the fact's source? | Both | Tool gate, audit log | PR1 (log part), T2, A1, A2 |
| **Policy table:** who owns the file, and does a change need both? | Both | Tool gate | B4, P3 |
| **Sandbox:** are folder limits and no shell enough on the student's computer, or is a container needed? One sandbox per student or per install? Who makes the semester `AGENTS.md`? | Both | Folder initialization | PR1 (sandbox part), D10, F1, F3, F4 |
| **Terminal app:** which library, and who builds which screen? | Both | Terminal app | W1, W2 |
| **Intake:** which file types, and one model call per file? Are private Google Docs and Notion pages supported? | Joseph | Intake | C1, C2, Q4 |
| **Evaluation:** which AgentDojo suites and which numbers? Does the synthetic class also run? Which providers? | Joseph; both for providers | Evaluation | E1, E2, Q8 |
| **Persona text:** can text from an upload reach `AGENTS.md`, and what size limit applies? | Both | `AGENTS.md` merge | A3, A6 |
| **Subagent defaults:** does every subagent get an explicit tool list and every safety middleware? | Nico | Tool gate | Issue #11 |
| **Web links:** may the main agent open a link that the student pastes? | Nico | None | P2 |
| **Fact checks:** may a second source flag a change to a strong fact? Do dates and weights get an extra check? | Joseph | None | C6, C7 |
| **Template tool:** Jinja2 or LangChain templates? | Both | Prompt move | PC1 |
| **Log upload:** which fields, and which server? | Both | None | Q7 |
