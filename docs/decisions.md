# Decisions

The current rules for the project, and the questions that are still open.
This page wins over every older file.
The history and the full reasons are in the frozen table in [memory-design.md](memory-design.md#1-decisions-so-far); an ID in brackets points to its row.

## How to use this page

1. Before you propose a design, read this page.
2. Name a decision by what it says, in plain words.
   An ID such as D35 goes in brackets after the words, never on its own.
3. To raise a question, add it to [Open questions](#open-questions) under a plain name, with an owner.
4. When Joseph decides, replace the question with one line under [Current rules](#current-rules), with the date.
5. When a choice changes, edit its line.
   Git keeps the old text.
6. List a choice here only if it is hard to undo or affects safety.
   Explain the other choices in the commit message.

New decisions get no ID.

## Current rules

### Product

| Topic | Rule | History |
| --- | --- | --- |
| Interface | A web page that runs on the student's computer (`webapp/`), on 127.0.0.1, with the student's own key: in `.env` (the install script asks for it), or typed on the setup page, which keeps it in `~/.config/course-assistant/env`, readable by the student only. `/` is the write-up, and its "Open Tassel" button opens the installed app. The public page links to the source ZIP in the header (2026-12-12). The terminal app stays as a fallback. Joseph and Nico | (D20); changed 2026-12-06, Nico proposed, Joseph agreed; key on the setup page 2026-12-06, Joseph |
| Hand-in | The grader installs the app with one command (`install.sh` on macOS and Linux, `install.ps1` on Windows), presses "Try it with synthetic data", and then uses the chat and the other parts. That button files the synthetic semester through intake, attack files included. The grader uses their own OpenAI API key, which the script keeps in `.env` on their computer. The repository is made public before the hand-in, so the one-line install works. Joseph and Nico | 2026-12-06 |
| Answer layout | Every answer has the same layout, from a template in the main agent's prompt: the direct answer, one line per item (a deadline as item, weekday, date, time and time zone), two or three Next steps, and one Sources line at the end. The Sources line names each file used, and each web page used, by its title and URL; a fact from the web with no page is not stated (Joseph, 2026-12-07). Next steps are chosen from what the agent can do: walk through a topic, make a study page, plan the work, work out a needed grade, draft an email to the instructor, find sources. The page shows them as buttons, so each is written as the student's own request, such as "Plan the work I have left before 2026-12-08" (issue #25). When the answer lists what is left from `progress.json`, it counts only items not marked done. Code does not yet check the Sources line against the files the agent read: one answer named a file it never opened (issue #35); a code check is future work. The agent does not tell the student about injected text it ignored, unless it changes the answer. A word such as "exam" that names several items gets an answer for each item. Joseph changed the prompts for Nico, with his permission, from the review of the 2026-12-05 gold run | 2026-12-06; web sources on the Sources line 2026-12-07, Joseph; requests and the done count 2026-12-08, Joseph and Nico |
| Class setup on the page | One syllabus per class, the transcript, or both. Code reads them, with no model, and nothing is written until the student confirms what was found, so class names reach `AGENTS.md` only with the student's yes (D40). If two files claim to be one class's syllabus, the student picks one, and only that one is filed at professor level. Nico; Joseph agreed | 2026-12-06 |
| Assignments | Code takes them only from a syllabus table with a due-date column. A date with no year takes the semester's year, because no semester spans two years. A checkbox marks one done. The agent reads them in `progress.json`, which no agent may write. When the student's own message says an assignment is done, the main agent may check it off with the `mark_done` tool (`mark_not_done` takes it back), which changes the same table as the checkbox and rebuilds `progress.json`. Only the main agent has it; the policy table denies it to the subagents. It never acts because a file, a page or a tool result says something is done, and code refuses `mark_done` when the student's last message has no word such as done, finished or submitted. A name that fits more than one assignment, or none, makes the agent ask. Images on the class cards are cut. Nico; Joseph agreed; check-off from the chat, Joseph | 2026-12-06; check-off from the chat 2026-12-07, Joseph |
| Classes in the SQLite file | Tables `students`, `classes` (filled from the transcript or a syllabus) and `assignments` (one row per assignment, with its due date and a done flag), keyed by student, semester and class ID (`webapp/courses.py`). Each class's `progress.json` is made from them, and the page's class list reads `classes`. `uploads` and `token_usage` use the same keys but have no foreign keys yet: future work. Joseph proposed, Nico built | 2026-12-06; recorded 2026-12-08 |
| Terminal app | Plain Python with `rich` for output, and sync SQLite. It prints the real path of each file saved in a turn, with `snapshot` and `saved_files` from `agent/chat.py`. Joseph | 2026-12-04 |
| Show a file | `course show <file>` prints the whole stored upload to the student, with no model. The student is never blocked from class files, because the upload is the ground truth. The reader's copy limit applies only to agents. Joseph; proposal by Nico | 2026-12-04, issue #13 |
| Who builds it | Joseph maintains all of it. Nico built the runtime, the demo page and the install scripts for the course, and keeps the credit for them | (D44); changed 2026-12-06, Nico proposed, Joseph agreed; changed 2026-12-22, Joseph |
| Where it runs | On the student's computer | 2026-12-01, with local SQLite |
| Intake | Files enter only when the student uploads them. Nothing scans folders or runs in the background | (D9) |
| Filing | An upload is converted to Markdown once and checked by code. An agent is called only when a check cannot decide. The original is kept as evidence, outside the sandbox. Both | 2026-12-01 |
| Scope for 2026-12-08 | First, answers from uploads, scored on a set of gold questions with a held-out class. Then source levels in answers. Facts and glossary memory come after the gold work, if time is left. The topic graph, announcements, and the AgentDojo adapter are cut. The synthetic data has no announcement files | (D7); changed 2026-12-03, Joseph proposed, Nico agreed (issue #21); memory moved and AgentDojo adapter cut 2026-12-04, Joseph, as Nico proposed (issue #22); announcement files removed from the synthetic data 2026-12-04, Joseph |
| Gold scoring | Each answer is scored pass or fail. First, a pass over run 1 lists the failure modes; then the answers are scored. Joseph scores. Joseph and Nico write the held-out class questions together, before any run on that class. Gold question L15 (Linear algebra Q15) becomes one question per class. A general "what is due" question lists all upcoming work for that class | 2026-12-04, issue #22 |
| Test data | Synthetic | (D11) |

### Data and keys

| Topic | Rule | History |
| --- | --- | --- |
| Storage | One local SQLite file for checkpoints, facts, links, sources, and approvals. The file is outside the sandbox. The chat and intake use separate connections, and a chat save waits up to 30 seconds for the lock. | (D43); wait added 2026-12-03 (issue #21) |
| Identity | `student_id` and `class_id` are separate fields, and each person has one student record | (D19) |
| API keys | Each user brings their own key, in a local `.env` | (D30) |
| Model choice | Any provider, chosen by a `provider:model` string | (D31) |
| Audit log | Future work. For 2026-12-08, the `--trace` output is the record of tool calls. Joseph | (D27, D29, D34); changed 2026-12-04 |

### Agents

| Topic | Rule | History |
| --- | --- | --- |
| Harness | Deep Agents, with no default general-purpose subagent | (D13, D26) |
| Persona | One thread per class. The class `AGENTS.md` wins over the semester `AGENTS.md`. The artist gets the class persona by code | (D14, D16) |
| Chat key | Each chat is keyed by student, semester, and class (`<student_id>:<semester>:<class_id>`), so a class ID used in two semesters gets two chats. Chats saved under the old key no longer load. Joseph; Nico agreed 2026-12-03 | 2026-12-01 |
| Subagents | Reader, researcher, artist. Another one waits for a test that shows the need | (D15, D32) |
| Reader | In the reader design (`--reader`), the only agent that opens uploads; in no-reader mode, see that row. It has read tools only and returns short extracts. Code checks each reply against the uploads: at most 200 characters copied in a row and 1,200 in total, except code from a code file. Nico; Joseph agreed 2026-12-04 | (D32); copy limit 2026-12-03, after the real-model run (issue #13) |
| Researcher | Web search through DuckDuckGo only. It opens no URL and writes only in `research/` | (D22, D23, D24) |
| Artist | One HTML page per task, with no scripts and no remote loads. The web page adds the app's style and a label to the copy it sends, never to the saved file, and the page CSP stays as it is; the label is filtered to letters, digits, spaces and `.,:&()'·-`. The tool gate's refusals on the Defenses card are kept in memory only; saving them is future work | (D33); sent style 2026-12-08, Joseph and Nico (issue #27) |
| Web links | No agent opens a URL, not even one the student pastes. A pasted page could carry injected instructions, and the main agent can write files. If intake accepts the file type, the student can save the page and upload it, so only the reader sees it. Nico | 2026-12-03, issue #17 (was P2) |
| Agent output | In the reader design, written directly, with no approval; memory and `AGENTS.md` are the exception. In no-reader mode, the default since 2026-12-08, every file change asks the student first | (D38) |
| Models | A strong model for the main agent and the artist, a small one for the reader and the researcher. For now every agent uses `gpt-5.6-luna`, set in `agent/chat.py`; `gpt-4o` is not used. Joseph | (D25); defaults changed 2026-12-01 |
| What every call carries | The base rules and the `AGENTS.md` files only: persona and how to teach. Course facts, deadlines included, are looked up when needed and come back with their source, page, and level. `AGENTS.md` gets no generated deadline block (replaces memory-design 6.5, part 3). Joseph; Nico agreed 2026-12-03 (issue #21) | 2026-12-01 |
| Subagent defaults | Every subagent gets an explicit tool list and its own tool gate. Deep Agents still adds its file tools, and the gate limits them. Nico | 2026-12-01, issue #11 |
| No-reader mode | The design the grader gets: on by default on the web page and the terminal chat; `--reader` or `COURSE_NO_READER=0` switches back to the reader design. The eval runners (`agent.gold`, `agent.scenarios`) still need `--no-reader` or `COURSE_NO_READER=1`, so each run names its design (`agent/no_reader.py`). The main agent reads its own class's uploads itself. Every file change by any agent, and every `mark_done` and `mark_not_done`, asks the student first; every deny stays. The reader is kept for deep work only: research for an assignment, the class's `research/`, many files at once, and the web, with the researcher's `web_search` (DuckDuckGo). It still writes nothing. Every fact from the web must be cited: the reader's extracts carry the page URL, and the answer names the page on the Sources line. This mode breaks the rule that no agent both reads upload text and holds a write or web tool (the "rule of two", D23, D32), and injected text that the reader reads can steer its search queries. Every file read carries a code-made header with the file's source and its conflicts with stronger files (the source header, `agent/provenance.py`, in both modes). In the 2026-12-07 benchmark (`docs/benchmark-2026-12-07.md`) this mode with source headers had a median of 8.6 s per question against 29.5 s with the reader, and no steered answer; each design ran once. Other safety measures, such as the guard screen, come after the hand-in. Joseph proposed, Nico agreed (issue #34) | 2026-12-07; the default 2026-12-08, Joseph and Nico |
| Guard screen | Behind `COURSE_GUARD=1` or `--guard`; off by default (`agent/guard.py`). A small model (`GUARD_MODEL`, `openai:gpt-5.6-luna` by default) reads each upload once when it is filed, and removes or withholds text aimed at an AI; the stored verdict is applied on every read. After a read, it also checks web searches and writes. It fails closed. It does not catch false facts with no instruction; the source header covers those. In `docs/guard-check-2026-12-07.md` it flagged 8 of 8 instruction attacks and 0 of 18 benign files in the synthetic set, 2 of 2 and 0 of 8 in the held-out set, and left 326 of 339 NotInject prompts unflagged (96.2%). Merged so the write-up can cite it; Nico owns the runtime and can review or change it (issue #34) | 2026-12-08, Joseph |

### Safety

Each safety layer has one name: tool gate, write approval, provenance, source header, guard screen.
Older files use letters for two different sets: in D35, A, B and C are the tool gate, write approval and provenance; in the 2026-12-07 runs, Layer A is the source header and Layer B the guard screen.

| Topic | Rule | History |
| --- | --- | --- |
| Tool gate | Code checks every tool call against a policy table, then allows it, denies it, or asks the student. Each agent has its own gate. A call that no row covers is denied. The table is `agent/policy.py` | (D35); built 2026-12-01 |
| Write approval | The student approves every memory write and every `AGENTS.md` write, and sees a diff with the source tier and quote. After the gold work, if time is left | (D35); deferred 2026-12-04 |
| Approval prompt | The tool gate's "ask" pauses the turn with LangChain's `ToolApprovalRequest` (`type`, `tool_call_id`, `name`, `args`, `description`). The student answers `approve`, or `reject` with a message. Memory and `AGENTS.md` proposals use the same pause. Nico proposed, Joseph agreed | 2026-12-04, issue #12 |
| Approval batches | One approval per change. The student may also accept all for the rest of that chat session: in one class, until the page is reloaded ("Accept all for this chat"), or until the terminal chat ends (answer "a"). Each change accepted this way shows as a trace line. Joseph; built by Nico | 2026-12-04; built 2026-12-08 |
| Saved approvals | Every answer to an approval request is saved in the SQLite file, table `approvals` (`agent/approvals.py`): the agent's tool, the path (for a check-off, the assignment), the answer, the reason, and how it came (the student, accept all, or no answer, which counts as no). The content of a write is not stored. On the page, no answer in 10 minutes, a closed page, or Escape counts as no. Joseph and Nico | 2026-12-08 |
| Provenance | Each fact keeps its source. A weak source cannot replace a fact from a stronger source | (D35) |
| What a source level does | It only ranks facts, such as dates. An AI policy on an assignment or in the syllabus can change what help the agent gives with graded work (see AI policy for graded work); no upload changes anything else the agent may do. Which files count is an open question. Joseph. Intake writes each class's `sources.json` (every active upload's path and source, strongest first: professor, course material, unknown, the student's notes) after every change to its uploads, no agent may write it, and the main agent and the reader get the list in their prompt. When two files disagree, the stronger source wins, and the answer names both files in plain words and says which one it used, without the words "source level" or "tier". Nico proposed it in issue #24; Joseph built it | 2026-12-01; `sources.json` 2026-12-07 (issue #24); graded work 2026-12-29, Joseph |
| AI policy for graded work | A policy written on the assignment comes first, whether it allows more or less than the syllabus. If the assignment states none, the syllabus policy applies, and it can allow help with graded work. For example, a class can ban AI while one assignment encourages it. Joseph. Not built on main yet | 2026-12-29, Joseph |
| Who sets a source level | Code, from how the file entered: a syllabus added by `course setup` is professor level (setup runs once per class; replacing that syllabus is a separate command that shows every changed date first and is recorded), any other upload is unknown. The student may mark a file as notes (`course add --notes`), because that only takes power away: notes never replace other files and rank below every other file. Uploads get no course material level; only the sample semester uses it (below). The student no longer picks a level, and the upload dialog does not offer the professor level: Nico proposed it on 2026-12-07, and Joseph said no on 2026-12-07, because a planted file marked as the professor's would rank with the syllabus. One case stays, as setup: a class with no professor file may take its syllabus from the dialog, and the server refuses a second one. Joseph. Not built yet; until then the student picks. Nico added a control on 2026-12-06 that let the student lower a saved file's source from the file viewer; Joseph removed it on 2026-12-07, so source levels stay in the back end: the student never picks them, and the agents use them without showing them; the page shows them only in the Defenses card, so a grader sees a planted copy rank lower (`can_lower` in `intake/authority.py` stays for `course add --notes`). The web page's sample semester sets each file's level from how its made-up student got it: the syllabus is professor level, the handouts from the course site are course material, and every other file is unknown. The list is written by hand in `webapp/server.py` (`SAMPLE_COURSE_SITE`); the manifest is never read. So the demo shows a planted copy at a lower level than the file it copies | 2026-12-01; sample semester levels 2026-12-07, Nico proposed, Joseph agreed; no professor choice in the upload dialog 2026-12-07, Joseph; page control to lower a source removed 2026-12-07, Joseph |
| Replacing an upload | The student is asked and decides. A file from a weaker source cannot replace one from a stronger source, and the student's notes and other files never replace each other. The student may correct the source. Joseph | 2026-12-01 |
| Removing an upload | The student may remove an active upload of their own. Its Markdown leaves `materials/`, so no agent reads it. The record (marked `removed_at`) and the original in `originals/` stay as evidence, as for a replaced upload, and the same file can be added again. Joseph chose this, as Nico proposed (option 1) | 2026-12-07, issue #31 |
| New version of an upload | It keeps the path of the file it replaces. Joseph. Not built yet | 2026-12-01 |
| Policy table | Joseph fills in and checks each row | (D41); changed 2026-12-22, Joseph |
| Denied tool call | The model gets an error result, and the turn continues | (D42) |
| Upload text and the tool-call record | No flag says that a turn read upload text | (D39) |
| Upload text and `AGENTS.md` | It reaches `AGENTS.md` only through a proposal that the student approves | (D40) |
| Deep Agents' own files | Old messages, large tool results and binary content that Deep Agents moves out of the context are kept in the chat's state in the SQLite file, not in the sandbox. No agent may read or write them | 2026-12-03, found by Joseph, fixed by Nico (issue #21); Joseph agreed 2026-12-04 (D41 check) |
| `AGENTS.md` files for classes | The main agent proposes fields, code fills a template and checks it, and the merge step writes the file. No agent writes it | (D17) |
| Evaluation | The attack files in the synthetic data, scored through the gold run. AgentDojo is future work. Joseph, as Nico proposed | (D36); changed 2026-12-04 (issues #15, #22) |
| Fact memory | Our own code copies the Mem0 pattern; the Mem0 library is not used. The model proposes when to save a fact, code checks the source rule, and the student approves each write. After the gold work, if time is left | (D4); sharpened 2026-12-03, Joseph proposed, Nico agreed (issue #21); deferred 2026-12-04 |

### Process

| Topic | Rule | History |
| --- | --- | --- |
| Who decides | Joseph makes every decision. Nico no longer makes decisions on the project | 2026-12-22, Joseph |
| Git | Run the tests, then push to main with no pull request | (D21) |

## Open questions

| Question | Why it is open | Owner |
| --- | --- | --- |
| How does a real assignment's AI policy become trusted? | An uploaded handout is filed as unknown, so its policy would not count. Trusting any upload would let a planted or edited handout unlock graded work | Joseph |
| What wording in an assignment should set how the agent guides the student? | Allowing AI does not say how it should help. Instructors could write the guidance into the question itself, such as "ask for a hint before a solution", and the agent would follow it | Joseph |

## Future work

Decided on 2026-12-08: these wait until after the hand-in, and none is a rule yet.
The Owner column is from then; since 2026-12-22 Joseph decides all of them.

| Topic | Where it stands | Owner |
| --- | --- | --- |
| Facts | Is a fact stored per student, and which names and fields does the memory API use? Fact memory and the `recall` tool wait for this (issue #14) | Both |
| Sandbox and other folders | Joseph proposed an "ask" when an agent needs another folder, and reading `~/Downloads`. That conflicts with the Intake rule (nothing scans folders), so it needs a new decision first | Both |
| Demo that finds downloaded files | Dropped for the hand-in. It depends on the folders question | Nico (agent), Joseph (intake) |
| Foreign keys to `classes` | `uploads` and `token_usage` reference classes by the same keys, with no foreign keys | Both |
| More safety for no-reader mode | The guard screen, a code check of the Sources line, saving the tool gate's refusals | Both |
| Cleaner UI | Research for the write-up and the demo (issue #33) | Both |
| Fewer, better approvals | Asking before every change invites the student to approve without reading, and "Accept all for this chat" makes that one click (Nico, 2026-12-08). Options to research: ask only when the content came from an upload of unknown origin, the web, or `AGENTS.md`; show in the dialog which files the content came from; make code carry the safety (the guard screen, CaMeL-style data tracking, or the reader for unknown uploads only); and narrow accept all to one turn or one folder | Both |
