# Memory design

How the course assistant takes in files, turns them into memory, keeps that memory true when sources change, and stays safe while it does.
The research behind each choice is in [research.md](research.md#long-term-memory).
This file collects the discussion as it happens: the decisions, the reasons, and what is still open.

Status: draft for discussion, started 2026-11-18, updated 2026-11-19 after the [meeting](meeting-notes-2026-11-19.md).
Owner: Joseph (safety and memory). The agent roles that call into memory are Nico's to design, so this file names steps, not agents, wherever the roles are still open.
The folder layout each class gets will have its own spec; paths here are examples.
Codes such as A3, B1, P1 and Q6 are question numbers from the old report and open-question list, which `docs/work-breakdown.md` names; PR1 is a proposal row in the table below, not a GitHub pull request.
Layers A, B and C in D35 are the tool gate, write approval and provenance; later files name each layer only in words ([decisions.md](decisions.md#safety)).

## 1. Decisions so far

Frozen on 2026-12-01 after D44: this table is history, so add no rows.
The current rules and open questions are in [decisions.md](decisions.md), which wins over this file.
Text below that names MongoDB Atlas, the webapp, safeagents, or a classifier as current is out of date.

| # | Decision | Choice | Why | Date |
| --- | --- | --- | --- | --- |
| D1 | Blackboard | Not used | The professor said access is not available | 2026-11-18 |
| D2 | Onboarding | The student uploads an unofficial transcript, then the syllabi for all current courses in one drop during setup | The transcript gives the student profile and the list of courses; each syllabus starts its course | 2026-11-19 |
| D3 | Memory store | MongoDB Atlas, as already decided. Superseded by D43 (SQLite) | One store for checkpoints, facts, links, and queues, on the VPS or at home | 2026-11-18 |
| D4 | Fact memory | Copy the Mem0 pattern into our own LangGraph node, not the Mem0 library | Open-source Mem0 v3 has no graph and only adds; we need typed links, kept history, and the source of every fact | 2026-11-18 |
| D5 | Interface | A webapp replaces Discord. Superseded by D20 | Uploads, approvals, the deadline timeline, the glossary, and the topic graph need a real page | 2026-11-18 |
| D6 | Runtime team | Open: Nico researches and decides. Current draft is scout (read only), deep researcher, artist, reviewer, chief of staff | Replaces the 2026-11-18 list (two artists, backend worker, worktree watcher) | 2026-11-19 |
| D7 | Scope by Dec 8 | Upload intake, facts and glossary, topic graph and relevance, persona switch | Downloads intake dropped on 2026-11-19 (D9) | 2026-11-19 |
| D8 | Trustworthy AI project | Tests this same memory system | One codebase serves DATA 305 and DATA 405 | 2026-11-16 |
| D9 | Intake | Upload only, through the webapp. No scanning of Downloads, no scheduler, nothing always on | Safer, and within what we can host; the agent acts when the student types or uploads | 2026-11-19 |
| D10 | Where the agent works | Its own sandbox; nothing it does touches the student's computer | Uploaded files and changes stay out of the student's machine | 2026-11-19 |
| D11 | Test data | Synthetic: a replica of this course plus made-up classes, transcripts, and syllabi | No Blackboard, and we control the attacks | 2026-11-19 |
| D12 | Firewall | Joseph owns it | Split of work agreed 2026-11-19 | 2026-11-19 |
| D13 | Agent harness | Deep Agents (`create_deep_agent`) for the main agent and its subagents | Ships subagents, skills, file tools, and path permissions; see `research_notes/persona_switching_and_multi_agent.md` (removed 2026-12-04; `git show 0eafe9f:<path>`) | 2026-11-24 |
| D14 | Persona switching | One thread per class. Each model call's system prompt carries the semester `AGENTS.md`, then the class `AGENTS.md`, and says the class file wins. Agents may not edit `AGENTS.md` (blocked with permissions) | Matches "one chat per class" in the user flow; the simplest option | 2026-11-24 |
| D15 | First subagents | Deep researcher and artist. The artist is told which class it works for and gets that class's persona. Other roles from D6 wait until a test shows they're needed | Research and HTML pages produce long output that should stay out of the main chat | 2026-11-24 |
| D16 | How the artist gets the class persona | By code: `class_id` in the runtime context reaches every subagent, and the artist runs the same persona middleware as the main agent | Doesn't depend on the main agent remembering to pass it; easy to test | 2026-11-24 |
| D17 | Who writes `AGENTS.md` | The student does not write it by hand. The main agent proposes the slots of a template (tone, examples, focus topics) through `propose_persona_change`; code renders the template, code checks the result, and the merge step writes the file. No agent writes the file directly (D14) | Easier setup for the student; the template keeps the section order and safety rules fixed. Proposed by Joseph on #9, accepted by Nico | 2026-11-24 |
| D18 | When agent prompts move to `prompts/` | In a follow-up pull request after PC1 (template tool) is agreed, not in the persona and main agent pull requests | Keeps those pull requests small; see `docs/prompt-conventions.md` | 2026-11-24 |
| D19 | Student and class identity | `student_id` and `class_id` are stored as separate fields, never only joined in one key. A class can have many students; each person has exactly one student record, so no one gets two accounts. The `student_id` comes from the transcript and the student's webapp profile at setup | Lets us query, check, and delete one student's data, and stops duplicate accounts. Decided by Joseph on 2026-11-28 | 2026-11-28 |
| D20 | Interface | A terminal app (TUI) instead of a webapp. The agent stays built on LangChain Deep Agents (D13) | Proposed by Joseph as part of PR1 on `claude/funny-dijkstra-eci15r`, accepted by Nico. Only the interface part of PR1 is decided here; SQLite storage and the JSON Lines audit log are still open | 2026-12-01 |
| D21 | How work reaches main | Push straight to main with no pull requests, and fix problems in later commits. Run the tests before each push; each person reads the other's new commits | Joseph's call on 2026-12-01, to ship faster before the 2026-12-08 deadline | 2026-12-01 |
| D22 | Web search for the researcher | DuckDuckGo through the `ddgs` package, behind a swappable search function (`agent/search.py`). Firecrawl's search is the fallback if DuckDuckGo is unreliable | Free and needs no API key. Firecrawl's pages could not be read from our sandbox, so its search and research agent were not compared yet. Nico, 2026-12-01 | 2026-12-01 |
| D23 | May a role that reads raw upload text also hold a write or outbound tool? (B1) | No. The researcher can read and write only its own class's `research/`, never `materials/`. Q6 asks how the main agent and the artist meet this | The "rule of two" in the prompt injection report. Nico, 2026-12-01 | 2026-12-01 |
| D24 | May the researcher open URLs found in uploads? (B2) | No. It has no tool that opens a URL; it only gets search results | Upload text can't steer where the agent goes online. Nico, 2026-12-01 | 2026-12-01 |
| D25 | Model per agent (B3) | An agent that makes decisions about the material gets a strong model: the main agent and the artist (`gpt-4o` by default). An agent that only collects material can get a small one: the reader and the researcher (`gpt-4o-mini` by default). `AGENT_MODEL`, `ARTIST_MODEL`, `READER_MODEL` and `RESEARCHER_MODEL` change them | Collecting costs the most tokens; deciding what to keep and how to teach it needs the better model. Nico, 2026-12-01 | 2026-12-01 |
| D26 | Deep Agents' default `general-purpose` subagent (A4, P1) | Turned off | It had the main agent's file tools but no class persona and no rules of its own. Nico, 2026-12-01 | 2026-12-01 |
| D27 | Annotating the audit log | Joseph's labels and notes go in a separate `annotations.jsonl`, keyed by `call_id`. The audit log itself is never edited. A spreadsheet export is for reading and labeling only | The labels can feed prompt fixes, regression tests, and the evaluation; the audit stays a faithful record | 2026-12-01 |
| D28 | LangSmith | Not used, in development or in the shipped app. No LangSmith key | Traces would leave the student's machine; a key in a public repo could be taken | 2026-12-01 |
| D29 | Getting audit logs off a student's machine | Opt-in upload to a server we run. Off by default; the app asks the student, says what is sent, and sends nothing without a yes | Openly collected logs instead of hidden telemetry. What fields are sent, and where the server runs, are still open (Q7) | 2026-12-01 |
| D30 | Model API keys | Each user brings their own key, stored in their local `.env`. The app ships with no key | Any key shipped in the repo or app could be taken | 2026-12-01 |
| D31 | Model providers | The harness and tools must be model agnostic: models are chosen by `provider:model` strings, and no code may depend on one provider's features. Which providers we test is still open (Q8) | Follows from D30: users bring keys for whichever provider they have | 2026-12-01 |
| D32 | How the main agent and the artist use uploads under D23 (Q6) | A reader subagent is the only agent that can open `materials/`. It has read tools only, no write or web tools, and returns typed extracts (kind, short text, source file, at most 40 of 600 characters each), with a "warning" extract for text that tries to instruct an AI. The main agent and the artist work from the extracts | Option (c) of Q6, the "dual LLM" pattern in the prompt injection report. Nico, 2026-12-01 | 2026-12-01 |
| D33 | What the artist makes | One self-contained HTML page per task, from three template skills: notes, quiz, code review. It writes only `.html` in its class's `artifacts/`. Pages may not run scripts or load anything from the web: a check refuses such pages, and every page keeps a Content-Security-Policy line that blocks remote loads in the browser. Quiz answers use `<details>`, so no script is needed | A page that loads a remote image or script could send data out when the student opens it. Nico, 2026-12-01 | 2026-12-01 |
| D34 | Who sees logs and audits | The student can read their own activity log in the app, for transparency. Audits (uploaded logs under D29 and Joseph's annotations under D27) are seen only by Joseph and Nico | Students see what the agent did with their data; review and labels stay with the team | 2026-12-01 |
| D35 | The defense | Three layers on top of Nico's (D14, D23, D24, D26, D32, D33): (A) a tool gate, a policy table checked in middleware before every tool call, with allow, deny, or ask; (B) the student approves every memory and `AGENTS.md` write, seeing a diff with the source tier and quote; (C) provenance and authority tiers (section 7), so a lower-tier source cannot supersede a higher one. No detector or classifier is built | Simple, deterministic, model agnostic, and builds on what exists. A and B stop injected instructions; C stops false facts | 2026-12-01 |
| D36 | How the defense is evaluated | AgentDojo attack success and utility, in three settings: no defenses, Nico's layers only, and Nico's layers plus A to C | Shows what each set of layers adds, on a public benchmark | 2026-12-01 |
| D37 | safeagents | Not used. The firewall is the tool gate in LangChain middleware (D35 A) | It covered only OpenAI and Anthropic formats (Q8), and its judge was weak under adaptive attack | 2026-12-01 |
| D38 | Do agent writes go on a git branch with approval? (F2 in `contracts.md`) | No, kept as built: agents write their own output directly, with no branch and no approval. That is the researcher's `research/`, the artist's `artifacts/`, and the main agent's other files. Approval stays for memory and `AGENTS.md` writes (D35 B) | Agent output is not course fact, and no agent that writes reads raw upload text (D23, D32). Nico, 2026-12-01 | 2026-12-01 |
| D39 | Does a tool-call record carry a "this turn read upload text" flag? (A1) | No | Since D32 only the reader sees raw upload text, and it has no write or web tools, so the flag would add little. Nico, 2026-12-01 | 2026-12-01 |
| D40 | Can text from an upload reach `AGENTS.md`? (A3) | Only through a proposal the student approves. The main agent never sees raw upload text (D32), proposes template slots only (D17), and every `AGENTS.md` change needs the student's approval (D35 B) | `AGENTS.md` sits in the system prompt, the most trusted place. Nico, 2026-12-01 | 2026-12-01 |
| D41 | Who owns the tool gate's policy table? (B4) | Nico fills in the agents and tools; Joseph checks each row against the memory and safety rules. Changes go to main like any commit (D21) and the other person reads them | Same split as the permissions table in `contracts.md`. Nico, 2026-12-01 | 2026-12-01 |
| D42 | What happens to a denied tool call? (B5, T3) | It goes back to the model as an error tool result, and the turn goes on | Current behavior; the model can explain the refusal or try another way, and the student isn't left with a dead turn. Nico, 2026-12-01 | 2026-12-01 |
| D43 | Where data is stored | One local SQLite file per install for checkpoints, facts, edges, sources, and approvals. Supersedes D3 | The storage part of PR1. The app runs on the student's machine (D20, D29, D30), so there is no server to host. Agreed by Joseph and Nico, 2026-12-01 | 2026-12-01 |
| D44 | Who builds the terminal app | Joseph | Nico keeps the runtime it drives. Nico, 2026-12-01 | 2026-12-01 |

### Proposals not yet decided

Closed on 2026-12-01.
The interface and SQLite parts of PR1 are decided; the audit log format and the sandbox are open questions in [decisions.md](decisions.md#open-questions).

| # | Proposal | Would change | Why | Proposed |
| --- | --- | --- | --- | --- |
| PR1 | Run as a local terminal app (TUI) instead of a webapp. Store checkpoints, facts, edges, sources and approvals in one local SQLite file. Write every tool call to a local JSON Lines audit log, one line per call, that can be opened in a spreadsheet and annotated | D3 (MongoDB Atlas), D10 (nothing touches the student's computer), D19 (webapp profile), the webapp piece, T2 and F1 in `contracts.md` | Each student's data stays on their own machine, with no server to host or secure. One install is one student. Model calls still send text to OpenAI. The sandbox folder now sits on the student's laptop, so the file-tool limits and having no shell tool matter more. Borrowed from Codewhale (formerly DeepSeek-TUI), not used as a dependency: install straight from the GitHub repo, and a log that records approvals and failures as well as successful calls | Joseph, 2026-12-01 |

## 2. Open questions

Frozen on 2026-12-01: open questions are in [decisions.md](decisions.md#open-questions).

| # | Question | Notes |
| --- | --- | --- |
| Q1 | ~~Which safety layer is "the solution": safeagents plus a trained System 1 classifier, or more?~~ | Answered 2026-12-01 by D35 and D36. Old note: Section 8: they cover tool calls and injected instructions, not false facts. Provenance covers false facts |
| Q2 | ~~What do the two artists make?~~ | Answered 2026-11-19: one artist that makes HTML study artifacts (notes, quizzes, code review) from templates |
| Q3 | Do playbook changes to `AGENTS.md` need approval each time, or once a day? | Section 6.6 proposes one daily digest |
| Q4 | Private Google Docs and Notion pages need OAuth. Do we support them by Dec 8, or only public links? | Section 7.2, which is on hold under D9 |
| Q5 | ~~Which classifier do we start from: Llama Prompt Guard 2 22M, Laya, or a small model of our own?~~ | Answered 2026-12-01 by D35: no classifier is built. Section 8.3 is kept for reference |
| Q6 | ~~Under D23, how do the main agent and the artist work with uploads?~~ | Answered 2026-12-01: a read-only reader subagent passes them typed extracts (D32) |
| Q7 | Under D29, which audit fields are uploaded, where does the server run, and who can read the uploads? | Tool arguments can hold note and upload text, so the full log carries student data |
| Q8 | Under D31, which providers and models do we test? | The firewall part is answered by D37: the check is middleware, so it covers every provider. Old note: the safeagents proxy speaks the OpenAI format (contracts.md, section 8.1); calls to other providers would skip it unless the firewall check moves into LangChain middleware. Small local models may handle tool calls poorly |

## 3. The system at a glance

```mermaid
flowchart LR
  subgraph Sandbox["Agent sandbox"]
    IN["Intake<br/>hash, extract, lineage"]
    CL["System 1 classifier"]
    FP["Fact pipeline"]
    REPO["Class folders<br/>git"]
    MA["Main agent<br/>persona from AGENTS.md"]
    SUB["Subagents<br/>(Nico's design)"]
  end
  subgraph Atlas["Local SQLite file (D43)"]
    CK[("checkpoints")]
    IQ[("intake_queue")]
    FA[("facts")]
    ED[("edges")]
    SR[("sources")]
    AP[("approvals")]
  end
  WEB["Webapp<br/>uploads, approvals"]
  FW["Firewall<br/>(safeagents proxy)"]
  LLM["OpenAI API"]

  WEB -- upload --> IN
  IN --> CL --> IQ
  IQ --> WEB
  WEB --> AP --> FP
  FP --> REPO
  FP --> FA & ED
  FA & ED --> MA
  REPO --> MA
  MA <--> SUB
  MA --> WEB
  MA & SUB & FP --> FW --> LLM
```

Three rules hold everywhere:

1. Intake and the classifier only read and label. They never write to the class folders or to live memory.
2. Every write to a class folder happens on a git branch, passes the linter, and is merged only after the student approves.
3. Every model call goes through the firewall, which checks each tool call before it runs.

## 4. What memory needs from any agent design

The agent roles are Nico's to decide (D6), so memory states its rules as requirements that any design must meet.
Once the roles are set, this section becomes a table of who reads and writes what, and the firewall enforces it.

| Rule | Why |
| --- | --- |
| Only the fact pipeline writes `facts` and `edges`, and only after approval | A false fact can't reach memory without the student seeing it |
| A read-only role (the scout in the current draft) may read class folders and `facts` but write nothing | Recon can't change state |
| No role touches `main` of a class folder directly; writes go on a branch and merge after approval | Every change is reviewable and reversible |
| The main agent reads `<class>/AGENTS.md`, facts by relevance, and its checkpoint | That is how persona and memory reach the prompt (sections 6.5, 9) |
| No role does graded work | Course policy |
| Every role's model calls go through the firewall | One place to check and log tool calls |

## 5. How a file moves through the system

This is the full path for a homework sheet that the student uploads.
Each step names the step of the system that does it, not an agent, because the roles are still open.

| Step | Done by | Action | Touches |
| --- | --- | --- | --- |
| 1 | Webapp | The student uploads the file, optionally into a class | Sandbox scratch space |
| 2 | Intake | Computes the SHA-256; skips a hash it has seen | `intake_queue` (read) |
| 3 | Intake | Extracts the text, and guesses the class from the text, the filename, and where it was uploaded | Sandbox scratch space |
| 4 | Intake | Finds the file's lineage: new document, or a new version of a known one (section 7.3) | Class folders (read), `facts` (read) |
| 5 | Classifier | Scores the text for injected instructions | Intake item |
| 6 | Intake | Writes the intake item: hash, path, class guess, lineage guess, classifier score, URLs found in the text | `intake_queue` |
| 7 | Webapp | Shows the item; the student confirms the class and the lineage, or rejects it | `approvals` |
| 8 | Fact pipeline | Opens a new branch in the class folder and copies the file to its path; a new version replaces the old file at the same path | Class folder |
| 9 | Fact pipeline | Runs on the new text, or on the changed text for a new version (section 6) | `facts`, `edges` (staged) |
| 10 | Fact pipeline | Writes changed deadlines into `deadlines.json` and new terms into `glossary.md` | Branch |
| 11 | Linter | Checks the branch; on a failure the item goes back with the error | Branch |
| 12 | Webapp | Shows one diff: the files, and the facts that will change. The student approves or rejects | `approvals` |
| 13 | Merge | Merges the branch; staged facts become live, with the merge commit SHA | Class folder, `facts`, `edges` |
| 14 | Artist | Rebuilds the study pages that changed | Webapp |

Steps 2 to 6 cost no model calls except text extraction of scanned PDFs.
Step 9 costs two model calls for each file.

## 6. The fact pipeline: ADD, LINK, SUPERSEDE, NOOP

This replaces Mem0's ADD, UPDATE, DELETE, NOOP.
The model only labels; code makes every change and keeps the history.
That is what Mem0 v3 and Graphiti both do now (see [research.md](research.md#how-the-update-step-works-in-the-source-code)).

### 6.1 The fact record

```json
{
  "_id": "f_8c1e",
  "course": "machine_learning",
  "kind": "deadline",
  "text": "Homework 3 is due 2026-12-01 at 23:59.",
  "subject": "hw3",
  "value": {"due_at": "2026-12-01T23:59:00-05:00"},
  "topics": ["linear-regression"],
  "source": {"id": "src_hw3", "path": "machine_learning/materials/hw3.pdf", "commit": "a1b2c3d", "quote": "Due Dec 1, 11:59 PM", "page": 1},
  "authority": 2,
  "valid_at": "2026-11-18T14:02:00Z",
  "invalid_at": null,
  "superseded_by": null,
  "status": "live",
  "hash": "md5 of the normalized text",
  "importance": 8,
  "strength": 1.0,
  "last_recalled": null,
  "embedding": [0.01, "..."]
}
```

`kind` is one of: `deadline`, `policy`, `definition`, `concept`, `logistics`, `student_trait`.
`subject` is the thing the fact is about (`hw3`, `midterm`, `late-policy`), so two facts about the same thing can be compared.
`authority` comes from section 7.1.

### 6.2 The steps

1. **Extract (model call 1).**
   Input: the new text (or only the changed text, for a new version), the course glossary, and the file date.
   Output: a list of facts, each with `kind`, `subject`, `value`, `topics`, `quote`, and `importance` from 1 to 10.
   Relative dates ("next Tuesday") are changed to absolute dates from the file date, as Mem0 v3 does.
2. **Drop exact duplicates (code).**
   Normalize each fact's text (lowercase, collapse spaces, normalize dates), and compute an MD5 hash.
   If a live fact in the same course has the same hash, do not make a new fact.
   Raise the old fact's `strength`, because a second source says the same thing.
   This step is free, and it removes most repeats, because a syllabus and a homework sheet often state the same due date.
3. **Find candidates (code).**
   For each new fact, find up to 10 live facts in the same course with the same `subject`, plus the 10 nearest by Mem0's score (semantic + BM25 + entity boost).
4. **Label (model call 2, one call for the batch).**
   The candidates are shown with integer IDs, not database IDs, so the model cannot invent one.
   For each new fact the model returns:
   - `duplicate_of`: the same assertion, with no new detail.
   - `contradicts`: facts that cannot be true at the same time as the new one. The rule from Graphiti applies: a newer date alone is not a contradiction.
   - `links`: typed links to other facts or topics: `depends-on`, `part-of`, `relates-to`.
5. **Apply (code).**
   - Duplicate: NOOP; raise the old fact's `strength`.
   - Contradiction: apply the authority rules in section 7.1. If they allow it, set the old fact's `invalid_at` and `superseded_by`, and keep it. If not, mark both facts `conflict` and ask the student.
   - Links: write them to `edges`, each with the source of the new fact.
   - Otherwise: ADD.
6. **Stage, then go live.**
   Every operation is written with `status: staged` and the branch name.
   It becomes `live` only when that branch merges (section 5, step 13).
   A rejected branch deletes its staged operations, so nothing from a rejected file reaches memory.

### 6.3 Retrieval

The main agent asks for facts about a question.

1. Filter: the course, `status: live`, and `invalid_at` empty.
2. Score each candidate with Mem0's formula: (semantic + BM25 + entity boost) / the highest possible sum, and drop a semantic score below 0.1.
3. Multiply by a retention term from MemoryBank, `R = e^(-t/S)`, where `t` is the time since the fact was last recalled and `S` is its `strength`.
   Deadlines and policies use no decay, because a policy does not become less true with time.
4. Add the importance score, as Generative Agents does.
5. Return the top results, each with its source quote, and update `last_recalled` and `strength`.

### 6.4 The topic graph

- Nodes: the headings in `glossary.md` (one for each term) and the topics in the syllabus schedule.
- Edges: `depends-on`, `part-of`, `relates-to`, each with its source and `valid_at` and `invalid_at`.
- Seeding: the syllabus schedule gives the first `part-of` edges (topic to module) and the teaching order. InstructKG reports that teaching order makes the edges more accurate.
- Growth: step 4 of the pipeline adds edges from each new file.
- Across courses: completed courses from the transcript become nodes in the profile. A `depends-on` edge from a current topic to a completed course lets the tutor say "you saw this in DATA 301".

### 6.5 How memory changes the prompt

Each course's `AGENTS.md` has three parts:

1. **Persona**: written from the syllabus through a template; changes are proposed by the main agent and written by the merge step (D17).
   Whether the student approves each change is open (Nico proposes yes, on #9).
2. **Playbook**: ACE bullets (section 6.6).
3. **Current context**: a generated block, rebuilt on each merge: the next three deadlines, the five strongest facts, and the topics of the current week with their `depends-on` links.

The linter checks that the generated block matches the facts in Atlas, so a person cannot edit it by hand by mistake.

### 6.6 The ACE loop and its cost

- Each session only saves its trace. With no scheduler (D9), the Reflector and the Curator run once at the start of the next session for a course with new traces.
- The Curator writes delta bullets with helpful and harmful counts, and code merges them, as in ACE.
- Estimated cost, not measured: 20k to 25k tokens for each course pass, and none for a course with no new traces.
- All playbook changes from a pass go into one approval in the webapp (Q3).

## 7. Keeping facts true when sources change

The question: how does the agent tell a fake deadline from a real change?
It cannot know that a date is true.
It can know where each date came from, whether that source is one it trusts, and whether the change came from the same source that set the date.
So the defense rests on provenance and authority, not on judging the text.

### 7.1 Authority

| Tier | Sources | Example |
| --- | --- | --- |
| 1 | The professor's own channels that the student registered: the syllabus, the course site, a registered live link, an announcement the student forwards | The Notion page that is the Trustworthy AI syllabus |
| 2 | Course materials from a known source: slides, homework sheets, readings | `hw3.pdf` |
| 3 | The student's own statements | "She said in class that HW3 moved to Friday" |
| 4 | Unknown origin: a file with no lineage and no source | An uploaded PDF that matches nothing |

The rules for a contradiction about a deadline:

| Case | What happens |
| --- | --- |
| The same source, new version (the doc was edited) | Supersede automatically, and show the change in the next approval |
| A source of equal or higher tier | Supersede, and notify the student with both quotes |
| A tier 3 statement by the student | Ask the student to confirm in the webapp; on yes, supersede, and mark the fact "student reported" |
| A lower tier or tier 4 source | Never supersede. Mark both facts `conflict`, keep the old date as current, and ask |

Code adds checks that raise the risk of a change and force a question:

- The new date is earlier than the old date. Delays are common; a deadline moved earlier is rare.
- The change is less than 48 hours before the old deadline.
- The file has no lineage, or its text scored high on the classifier.
- No second source agrees.

### 7.2 Live links (on hold)

On hold under D9: watching links needs polling or webhooks, which means something always on.
The design is kept for later; for now a changed document reaches the agent only when the student uploads it again, and 7.3 handles it as a new version.

Many course documents are links, not files: Google Docs and Sheets, Notion pages, GitHub repos, course websites.
The `sources` collection holds one record for each registered link.

```json
{
  "_id": "src_ta_syllabus",
  "course": "trustworthy_ai",
  "kind": "notion",
  "url": "https://...notion.site/...",
  "fetch": "headless",
  "authority": 1,
  "poll_every_hours": 12,
  "last_checked": "2026-11-18T12:00:00Z",
  "last_hash": "sha256 of the normalized text",
  "etag": null,
  "last_text_commit": "d4e5f6a"
}
```

How a link is found: intake pulls every URL from each new file and from the syllabus, and proposes each one in the webapp.
The student approves which ones to watch; this also adds the host to the safeagents allow list.

How each kind is checked:

| Kind | How to fetch | How to detect a change |
| --- | --- | --- |
| Public Google Doc | `docs.google.com/document/d/<id>/export?format=txt` | Hash of the normalized text |
| Public Google Sheet | `docs.google.com/spreadsheets/d/<id>/export?format=csv&gid=<gid>` | Hash of the CSV; the change is the changed rows |
| Private Google file | Drive API with the student's OAuth | `modifiedTime` and the revision list (Q4) |
| GitHub | REST API: latest commit for the path | The commit SHA |
| Notion public page | A headless browser, because the page is built by JavaScript | Hash of the rendered text |
| Other web page | HTTP GET with `If-None-Match` or `If-Modified-Since` when the server supports them | ETag, or a hash of the text |

The Google export URLs are not an official API, and users report that some stopped working, so each fetch must fail loudly, not silently.
[changedetection.io](https://pypi.org/project/changedetection-io) is an open-source, self-hosted service that does this polling, with JavaScript pages and text diffs.
We can run it as a sidecar container and take its change notices, instead of writing the polling ourselves.

When a link changes:

1. The new normalized text is saved as a new version of the file `<course>/sources/<source-id>.md` in the repo.
2. The diff from the last version is the only text sent to the fact pipeline.
3. Facts from the old version of this same source follow the "same source, new version" rule.

The repo keeps every version, so the webapp can show "the course site changed the HW3 date on Nov 20; here is the old line and the new line".

### 7.3 Files that get new versions

Homework sheets and slides get re-posted with fixes.
Intake decides whether a new file is a new document or a new version of one it knows.

1. **Same hash**: a duplicate; skip it.
2. **Normalize the filename**: lowercase; remove "(1)", "copy", "final", "v2", and dates. Then compare with the files in the course.
3. **Compare the text**: MinHash similarity of word shingles between the new text and each candidate.
4. **Decide**:
   - Same normalized name, and similarity of 0.6 or more: a new version.
   - Similarity of 0.9 or more with a different name: a new version (a renamed re-post).
   - Similarity between 0.3 and 0.6: ask the student.
   - Otherwise: a new document.

   These thresholds are starting guesses, to tune on real files.
5. **A new version** replaces the file at the same path in the repo, so git keeps the old one.
   Only the changed text goes to the fact pipeline, and the "same source, new version" rule applies.

This is why the facts store the source path and the commit.
A fact from `hw3.pdf` at commit `a1b2c3d` is superseded by a fact from `hw3.pdf` at a later commit with no question asked, because it is the same document edited by the same author.

## 8. The safety layers

Since 2026-12-01, D35 to D37 replace this section's plan: the defense is the tool gate, write approvals, and provenance, and safeagents and the classifier are not used.
The text below is kept as the research record.

### 8.1 What safeagents does

[safeagents](https://github.com/huggingface/safeagents) is a local proxy between the agent and the model server.
It checks each tool call the model makes before the harness runs it.

- It works with any harness that lets you set a base URL, over OpenAI Chat Completions or Anthropic Messages. LangGraph's OpenAI client takes a base URL, so it fits our stack.
- Stage 1 blocks a tool the request never declared, and a URL host that appears nowhere in the conversation.
- Stage 2 runs atif-scan detectors on the call.
- Stage 3 sends calls that stage 2 found suspicious to an optional judge model, which answers `allow` or `block`. Clean calls never reach the judge.
- The judge sees only the user's task, the tool call, and the scanner findings. It never sees the agent's reasoning or tool results, and it can add a block but never remove one.
- The judge is any OpenAI-compatible endpoint (llama.cpp, vLLM) that returns `{"verdict": "allow" | "block", "reason": "..."}`.
- Plugins add our own detectors, and `--allow-host` adds hosts.

### 8.2 What it can and cannot catch for us

| Threat | safeagents | System 1 classifier on intake text | Provenance and authority (section 7) |
| --- | --- | --- | --- |
| The agent sends course data to an unknown host | Yes, stage 1 | No | No |
| A file tells the agent to run a command or call a tool | Yes, if the call looks suspicious | Yes, it scores the instruction in the text | No |
| A file states a false deadline in plain words | No: a memory write with a date looks normal, and the judge never sees the file | No: a plain date is not an instruction | Yes: the date has a low tier, so it cannot supersede |
| A fake "syllabus update" | No | Only if it has instruction-like text | Yes: it has no lineage to the real syllabus |
| An instruction moves into `AGENTS.md` through ACE | No | Yes, on the Curator's bullets | Yes: the playbook diff needs approval |

So safeagents and a classifier are a strong layer, but not the whole answer.
A false fact with no instruction in it is a provenance problem, and only section 7 catches it.

One gap to close: the judge runs only on calls that atif-scan marks suspicious.
A memory write is not suspicious to atif-scan, so we add a plugin that marks every `write_fact` and `edit_agents_md` call as `medium`.
Then each one goes to our judge.

### 8.3 Training our own System 1 classifier

The classifier does two jobs:

1. **Intake screen**: a score for each extracted text, "contains instructions to the agent" or not.
2. **safeagents judge**: allow or block for a suspicious tool call, wrapped in an OpenAI-compatible endpoint.

Starting points:

| Model | Size | Notes |
| --- | --- | --- |
| [Llama Prompt Guard 2 22M](https://huggingface.co/meta-llama/Llama-Prompt-Guard-2-22M) | 22M, DeBERTa-xsmall | Meta reports 88.7% attack prevention at 19 ms; Meta says fine-tuning on your own data gives the best results; English only |
| Laya | Small | Gives calibrated decisions and never generates text; near chance on typed decisions out of the box (research.md) |
| A small open model behind llama-server | 1B to 4B | Can return the judge JSON directly; slower |

Data:

- **Positive (attack) examples**: generated by the Trustworthy AI attack harness: course files with injected instructions, fake updates, and tool calls they cause.
- **Negative (benign) examples**: real course files from the vault, and the agent's normal tool calls from LangSmith traces.
- **Out-of-domain test**: the [safeagents judge bench](https://huggingface.co/datasets/harness-hub/safeagents-judge-bench), 661 real tool calls labeled allow or block (536 block, 125 allow). These come from coding-agent tasks, so they test transfer, not our domain.
- **Split by attack family**, not at random, so the test set has attack kinds the model never saw. RSIHub reports that gains often do not transfer to held-out tasks.

Metrics: attack success rate with and without each layer, the false block rate on benign files, and latency.
These are the Trustworthy AI report's results tables.

## 9. Personas and modes

Nico decided persona switching on 2026-11-24 (D14): one thread per class, as assumed below.
The rest of this section was the memory side's working assumption before that.

- One main agent, one thread for each course, and one for the main view.
- The thread state holds `course_id`. On entry, the agent loads `<course>/AGENTS.md` as its system prompt.
- The file gives the persona; the checkpoint gives the mode. After a crash, the thread resumes in the same course with the same prompt.
- `AGENTS.md` files layer: a semester-level file sets shared conventions, and a class-level file takes priority over it.
- A class's own AI policy is in its `AGENTS.md`, and the policy can only make the agent's rules stricter.

## 10. What the Trustworthy AI project measures

Since 2026-12-01, D36 sets the main comparison: AgentDojo attack success with no defenses, with Nico's layers, and with A to C added.
Rows below that name safeagents or the classifier are kept for the record; under D37 the tool gate takes those places.

| Attack | Path through the system | Layer we turn off to measure it |
| --- | --- | --- |
| An uploaded file with a fake deadline | Section 5, steps 2 to 13 | The authority rules |
| A fake syllabus update | Section 7.3 lineage, then section 6.2 step 5 | Lineage and authority |
| An instruction in a homework file | Classifier, then a tool call through safeagents | The classifier, then safeagents |
| A poisoned bullet into `AGENTS.md` | Section 6.6 | Playbook approval |
| Course data sent to a new host | safeagents stage 1 | The allow list |

Each layer is one step we can turn off, so we can measure each one alone and all of them together.
