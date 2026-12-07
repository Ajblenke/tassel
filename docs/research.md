History: parts of this file describe plans that were later dropped. docs/decisions.md holds the current rules.

# Research

Started from the Google Doc on 2026-10-26, and updated with what we found on 2026-11-01.

## Runtime

We chose LangGraph. See the decisions in [memory-design.md](memory-design.md#1-decisions-so-far).

- [LangGraph checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers.md): `sync` writes each checkpoint before the next step, and `exit` cannot recover from a crash.
- [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts): on resume the node restarts from its first line, so side effects belong after the interrupt.
- [LangGraph functional API](https://docs.langchain.com/oss/python/langgraph/functional-api): a task that started but did not finish may run again, so side effects should be idempotent.
- [LangSmith cron jobs](https://docs.langchain.com/langsmith/cron-jobs) and [standalone server](https://docs.langchain.com/langsmith/deploy-standalone-server): cron is documented only for the hosted product and Agent Server, and standalone needs a license key, Postgres, and Redis.
- [LangGraph security advisories](https://github.com/langchain-ai/langgraph/security/advisories): check affected versions before pinning one.
- [pi durable](https://earendil.com/posts/pi-durable/): strong restart handling and stored timers, but TypeScript and experimental.
- [Timing analysis](timing-analysis.md) (2026-12-07): model output tokens set the time of a question; the local file tools take under 6 ms a call.

### Crash test

We killed LangGraph 1.2.19 mid task with SQLite checkpoints and no model calls.
This was a throwaway test, so the scripts are not in this repo.

- With `sync`, a crashed thread reported its pending work in 8 of 8 trials. With `async`, it reported nothing to do in 4 of 8.
- With `exit`, all progress was lost.
- Finished parallel steps did not rerun, and the step running during the crash restarted from its first line.
- A `@task` that had just finished reran in 4 of 5 `sync` trials when the crash came right after it, and in 0 of 10 with 50 ms or more of delay.
- An approval survived a restart.
- Two wakes on one thread ran at the same time with no error.

Not tested: real model calls, `RetryPolicy`, Postgres, or long uptime.
The LangGraph durable execution docs page serves the Persistence page instead, so we never read it.

## Agent patterns

- [Orchestration patterns](https://web.archive.org/web/20260810154704/https://patterns.smithers.sh/): not read yet.
- Persona switching and multi-agent patterns (LangChain, Deep Agents, Anthropic, OpenAI Agents SDK): notes added 2026-11-24 in `research_notes/persona_switching_and_multi_agent.md`, removed 2026-12-04; get them back with `git show 0eafe9f:research_notes/persona_switching_and_multi_agent.md`.

## LangChain and telemetry

- [LangChain agents docs](https://docs.langchain.com/oss/python/langchain/agents)
- [LangChain built in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in): includes `HumanInTheLoopMiddleware` and `SummarizationMiddleware`.
- [LangChain pricing](https://langchain.com/pricing): the free LangSmith plan has one seat and 5,000 traces a month, with 14 day retention.

Traces go to a third party and can contain course or user details.

## Models

- [Laya](https://huggingface.co/convaiinnovations/laya): a classifier that returns calibrated decisions and never generates text.
  Its model card does not mention PII, and it reports near chance results on typed decisions out of the box.
  It is a long term goal for us.

## Self improvement

- [Agentic Context Engineering: Evolving Contexts for Self Improving Language Models](https://arxiv.org/pdf/2510.04618)
- [RSIHub: A Composable Framework for Agent Evolution Methods](https://arxiv.org/pdf/2610.32253): keeps evaluation outside what the loop can change, and reports that gains do not always transfer to held out tasks.
- [backpass](https://github.com/kunchenguid/backpass): "gradient descent" for agent memory, as an analogy.
  An LLM judges transcripts, and bounded edits go through human review.
  It has no numeric loss, and it does not read LangSmith traces.

## Long-term memory

Added 2026-11-18, for the memory design.
Assumptions for this round: no Blackboard API, a transcript builds the student profile, each syllabus starts a course in a hub layout checked by a linter, and one durable agent per current course.
Most of these were read through abstracts, docs, and summaries, not the full papers.

### Similar projects

- [DeepTutor (HKUDS)](https://github.com/HKUDS/DeepTutor), [report](https://arxiv.org/pdf/2604.26962): the closest match.
  A knowledge base per upload set (LightRAG, vector plus graph), and a learner profile with a "weakness inventory" that memory agents build from traces.
  The student can read and edit the profile.
  The report says the work is not finished, and there are no classroom results.
- [OpenTutor](https://github.com/zijinz456/OpenTutor): create a course, upload files, get cited answers and a deadline planner.
  We found no memory across sessions.
- [Nura](https://gitea.com/marcchew/Nura/src/): upload a syllabus, get assignments and notes.
  We found no memory.
- [Khoj](https://blog.khoj.dev/posts/using-khoj-for-studying/): a general personal AI over your files, not per course.
- [TASA](https://arxiv.org/abs/2511.15163): a math tutor with a profile of stable traits, a log of dated learning events, and a forgetting curve for each concept.
  It reports 11.4% more learning gain than TutorLLM, self-reported.

No project we found keeps one always-on agent per course whose prompt changes over time.

### Facts and storage

History: the MongoDB Atlas notes below date from when Atlas was the planned store (D3).
On 2026-12-01 storage changed to one local SQLite file (D43), and Atlas is not used.
On 2026-12-03 the Fact memory row settled that our own code copies the Mem0 pattern, and the Mem0 library is not used.
For the current rules, see the Storage and Fact memory rows in [decisions.md](decisions.md).

- [Mem0](https://www.emergentmind.com/papers/2504.19413): extract facts, then an LLM chooses ADD, UPDATE, DELETE, or NOOP against similar memories.
- [Mem0 scoping](https://docs.mem0.ai/platform/features/entity-scoped-memory): memories are scoped by `user_id`, `agent_id`, and `run_id`.
  A filter on only `user_id` returns records with no `agent_id`, and an AND on both returns nothing, because one record never has both set.
- (History, replaced by D43 on 2026-12-01.) [Mem0 on MongoDB Atlas](https://www.mongodb.com/docs/atlas/ai-integrations/mem0/): a supported vector store, and its indexes build in the background, so early searches can be empty.
  It is separate from LangGraph's [MongoDB store](https://docs.langchain.com/oss/python/integrations/memory/mongodb-long-term-memory), so we call Mem0 from a node or tool ourselves.
- [Mem0 v3 migration](https://docs.mem0.ai/migration/oss-v2-to-v3): the open-source version removed every graph store (Neo4j and others).
  Graph memory is now only in the paid Platform, so we build the links between topics ourselves.

### Links between topics

- [A-MEM](https://proceedings.neurips.cc/paper_files/paper/2025/hash/19909c36f51abc4856b4560aff3d36d6-Abstract-Conference.html): notes with keywords and tags, in the style of a Zettelkasten.
  A new note links to similar notes and updates them, and the links have no type.
- [InstructKG](https://www.arxiv.org/pdf/2602.17111): typed course links, `depends-on` and `part-of`, that use the teaching order.
  It reports that LLM extraction alone does not give accurate course graphs.
- [Prerequisite graph from a graduate AI course](https://arxiv.org/pdf/2606.10736): GPT-4 found 54 topics and 47 prerequisite links in 26 lesson PDFs, and dropped links it marked as ambiguous.
- [Zep and Graphiti](https://www.emergentmind.com/papers/2501.13956): a contradicted fact gets an `invalid_at` time and is kept, not deleted.
  This fits facts that change, such as a moved due date.

### Ranking by relevance

- [Generative Agents](https://arxiv.org/pdf/2304.03442v2): score each memory by recency (decay since last access), importance (an LLM score from 1 to 10), and relevance (cosine similarity).
  It writes reflections when the summed importance of new memories passes a threshold.
- [MemoryBank](https://arxiv.org/abs/2305.10250): memories decay as `R = e^(-t/S)`, and each recall makes `S` larger.

### Prompts that change

- [ACE](https://github.com/ace-agent/ace): a Generator, a Reflector, and a Curator.
  The Curator writes small new bullets with helpful and harmful counts, and plain code merges, de-duplicates, and prunes them.
  This keeps the prompt from losing detail over many rewrites.
- [LangMem](https://blog.langchain.com/langmem-sdk-launch): semantic memory (facts), episodic memory (past runs), and procedural memory (the system prompt, rewritten by an optimizer).
- [Letta memory blocks](https://letta.com/blog/memory-blocks) and [MemFS](https://docs.letta.com/concepts/memfs): memory as Markdown files in git.
  Some files load every turn and others only when needed, and a background agent edits memory while the main agent is idle.
- [AGENTS.md patterns](https://codex.danielvaughan.com/2026/03/26/agents-md-advanced-patterns/): a deeper AGENTS.md wins over a higher one.
  We found no standard way to switch modes; tools use a launcher, a symlink, or an override file.

### How the update step works in the source code

Read from the `main` branches of `mem0ai/mem0` and `getzep/graphiti` on 2026-11-18.

- **Mem0, paper and v2.**
  One LLM call extracts facts.
  For each fact, a search finds similar memories, and a second call chooses ADD, UPDATE, DELETE, or NONE.
  The memory IDs are shown to the model as integers, not UUIDs, so it cannot invent an ID.
  A history table keeps the old and new text of each change.
- **Mem0, v3 (current).**
  `_add_to_vector_store` in `mem0/memory/main.py` has only ADD.
  One LLM call gets the 10 most similar memories and returns only the new facts, each with `linked_memory_ids`.
  The prompt links a new fact to an old one for the same topic, a changed preference, a next step, or a contradiction.
  An MD5 hash of the text drops exact duplicates in code.
  Old facts are never changed; facts with a past `expiration_date` are left out of search.
  Relative dates ("next week") are changed to absolute dates from the date of the message.
- **Mem0 v3 search.**
  `score_and_rank` in `mem0/utils/scoring.py`: (semantic + BM25 + entity boost) divided by the highest possible sum.
  A memory with a semantic score below 0.1 is dropped first.
  The entity boost is at most 0.5.
- **Graphiti.**
  For each new fact (an edge between two entities), it finds facts on the same pair and a wider set of candidates.
  One LLM call returns `duplicate_facts` and `contradicted_facts`.
  The prompt marks a contradiction only when both facts cannot be true, and never from recency alone.
  Then plain code compares dates (`_apply_temporal_invalidation` in `utils/maintenance/edge_operations.py`): the older fact gets `invalid_at` set to the new fact's `valid_at`, and `expired_at` set to now.
  If the candidate starts later than the new fact, the new fact is the one that expires.
- **What this means for us.**
  Both current systems moved away from letting the model delete.
  The model only labels (duplicate, contradiction, link), and code applies the change and keeps the history.

### Detecting changes in live documents

- [changedetection.io](https://pypi.org/project/changedetection-io): an open-source, self-hosted service that watches web pages, renders JavaScript pages, and shows text diffs.
  It could run as a sidecar container instead of our own polling code.
- Public Google Docs export as text at `/document/d/<id>/export?format=txt`, and Sheets as CSV at `/spreadsheets/d/<id>/export?format=csv&gid=<gid>` ([example](https://dev.to/googleworkspace/export-google-docs-as-pdf-without-the-docs-api-9o4), [Sheets](https://matrixify-excelify.medium.com/download-specific-google-sheets-tab-as-csv-file-e805ecef29fc)).
  These URLs are not an official API, and users report that some forms stopped working, so a failed fetch must be reported.
- Private Google files need the Drive API with OAuth, which gives `modifiedTime` and revisions.

### Memory poisoning

- [MINJA](https://arxiv.org/html/2503.03704v2): ordinary queries put false records into agent memory 98% of the time, in ideal test conditions.
- [Memory poisoning defenses](https://arxiv.org/abs/2601.05504): moderation filters did not stop it.
  The paper recommends a trust score and decay at retrieval time.
  For us, this means each memory records the file it came from, so a bad file can be removed with its memories.

## Eval tooling

### Langfuse source code (read 2026-12-05)

- [Langfuse](https://github.com/langfuse/langfuse), commit 3f5a1be of 2026-12-04, is MIT licensed outside its `ee/` folders, so its ideas and code can be reused with the license notice.
  It is React and TypeScript, so for our standard-library app we take the designs, not the code.
- **Trace tree** (`web/src/features/traces/types/treeNode.ts`, `components/SpanContent.tsx`): every step is a node with children, its own cost, and a cost summed over its children.
  A row shows the type, the name, its own time, and its own cost, or tokens when there is no cost.
- **Emphasis** (`fns/metricEmphasis.ts`): a row whose cost or time is 75% or more of the whole trace is shown stronger.
- **Levels** (`components/ObservationLevelBadge.tsx`): each step has a level (debug, default, warning, error), and only warning and error get a badge.
- **Several views of one trace**: a tree, a timeline, a flat log with tree indents, and a chat transcript.
- **Judge** (`worker/src/features/evaluation/evalService.ts`): the judge returns a score and its reasoning with structured output, and the reasoning is saved as the score's comment.
  A "trace transcript" evaluator lets the judge read the whole trace, not only the answer.
- **Scores**: a score config has a name, a type (numeric, categorical, boolean), and a range or categories.
  Human scores, judge scores and API scores share one table, so score analytics can compare a judge with a human (a confusion matrix).
- **Annotation queues**: a queue lists items as pending or completed, and the reviewer moves through them with next and back.
- **Experiments**: one run is the baseline, and other runs show the change on each item next to it.
- For us: the tree, the emphasis, and the warning level fit our step view; the judge-to-human confusion matrix and the baseline comparison fit our dashboard.

## Why students, and why a soundboard

Added 2026-12-06 for the project page.
First pass from search results and news coverage; check each number against its primary source before the page quotes it.

### How students use AI

- [Gallup and Lumina, State of Higher Education 2026](https://news.gallup.com/poll/704090/routine-college-students-despite-campus-limits.aspx): 57% of U.S. college students use AI for coursework at least weekly, about one in five daily (about 3,800 students, fielded 2025-10).
  The top reason students give is help to understand complex material.
  52% say at least some of their classes have no clear AI policy.
  48% at schools that discourage AI, and 27% at schools that prohibit it, still use it weekly.
- [RAND, 2026-03](https://www.rand.org/pubs/research_reports/RRA4742-1.html): AI use for homework rose from 48% to 62% of students aged 12 to 29 between 2025-05 and 2025-12.
  67% agree that more AI for schoolwork will harm critical thinking, up from 54%; 70% of college students agree.
  Nearly 80% say AI to understand an assignment is not cheating.
- [Inside Higher Ed survey, via Axios](https://axios.com/2026/08/04/college-ai-use-kogod-american-university): 85% of 1,038 students used generative AI for coursework in the past 12 months.
- [HEPI Student Generative AI Survey 2026](https://www.hepi.ac.uk/reports/student-generative-ai-survey-2026/): 94% of UK undergraduates use generative AI for assessed work.
- [Anthropic Education Report, 2025-04](https://www.anthropic.com/research/anthropic-education-report-how-university-students-use-claude): 574,740 student conversations sorted into direct and collaborative, for problem solving and for making output.
  Coverage says about 47% were direct, answers with little engagement; we have not found that number in Anthropic's own text yet.
- Survey numbers depend on the definition of use: ever, past year, or weekly.

### What it does to learning

- [Bastani et al., PNAS 2025](https://papers.ssrn.com/abstract=4895486): about 1,000 high school math students.
  With plain GPT-4, practice scores rose 48%, but exam scores without AI fell 17% below students who never had it.
  A tutor version that gives hints, not answers, raised practice scores 127% and removed most of the harm.
  The paper says students used the plain version as a "crutch".
- [Bastani et al., follow-up, via Wharton](https://knowledge.wharton.upenn.edu/article/when-does-ai-assistance-undermine-learning/): chess students with on-demand AI help gained 30%, against 64% with controlled help.
- [Kosmyna et al., MIT Media Lab, 2025, preprint](https://www.media.mit.edu/publications/your-brain-on-chatgpt/): 54 people wrote essays with an LLM, a search engine, or nothing.
  The LLM group had the weakest brain connectivity, the lowest sense of ownership, and the worst recall of their own essays.
  Small and not peer reviewed; the authors warn against overreading it.
- [Georgiou, 2025, preprint](https://arxiv.org/abs/2507.00181): lower cognitive engagement in the ChatGPT group than the control group.
- Pattern across these: AI raises performance while it is there, and learning depends on whether the design keeps the student doing the thinking.

### Where the friction is

- Wrong facts: in [a thematic analysis of 63 students](https://arxiv.org/html/2602.17671), the main complaints were made-up citations, false information, and confident wrong answers.
  In [Duke's student survey](https://ctl.duke.edu/caradite/ai-student-survey/ai-accuracy-and-limitations/), 90% want AI to be open about its limits.
- Unclear rules: per Gallup and RAND above, many classes have no clear AI policy, so students guess what is allowed.
- No course context: general chatbots do not know the syllabus, the deadlines, or the student's earlier work.
  We have no survey number for this yet; our own gold questions are the evidence.

### Teaching, not answering

- [Wang and Christie, "Lazy Theory of Mind Makes LLMs Bad Teachers", off policy, 2026-12-04](https://offpolicyinc.com/work/theory-of-mind/): frontier models lose a simulated student on 39% to 61% of turns.
  When asked, the same models say the student does not know the concept 79% to 89% of the time, but they do not act on it.
  The authors call this a belief-to-action gap: the model knows what the student lacks and explains past it anyway.
  More thinking tokens did not help, and a steering direction inside the model halved the error.
  Simulated students only, no human learners.
- For us: the agent should check what the student already knows and build from the student's own ideas, not hand over a finished answer.

## Not started

- Interface: Slack or Discord bot
- Blackboard API access
- Docker sandbox
- Compaction and context management
