# Research

Started from the Google Doc on 2026-10-26, and updated with what we found on 2026-11-01.

## Always on and durable agents

- [Stanford CS146S: How always on agents work](https://youtu.be/L1OBRtfPS34)
- [Always On Agents: A Survey of Persistent Memory, State, and Governance in LLM Agents](https://arxiv.org/abs/2606.30306)

> "Its competence and its liabilities both compound, and the substrate that lets it carry knowledge forward is the same substrate that lets a stale preference, a poisoned trace, or a lapsed permission govern an action taken months later." (p. 104)

Why it matters: this is why gathering telemetry will be useful.
The survey also proposes an evaluation protocol, AOEP-v0, that scores how an agent changes and recovers its state.
It could be useful for our tests, but so far we have only read the abstract.

## Runtime

We chose LangGraph. See the decisions in [memory-design.md](memory-design.md#1-decisions-so-far).

- [LangGraph checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers.md): `sync` writes each checkpoint before the next step, and `exit` cannot recover from a crash.
- [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts): on resume the node restarts from its first line, so side effects belong after the interrupt.
- [LangGraph functional API](https://docs.langchain.com/oss/python/langgraph/functional-api): a task that started but did not finish may run again, so side effects should be idempotent.
- [LangSmith cron jobs](https://docs.langchain.com/langsmith/cron-jobs) and [standalone server](https://docs.langchain.com/langsmith/deploy-standalone-server): cron is documented only for the hosted product and Agent Server, and standalone needs a license key, Postgres, and Redis.
- [LangGraph security advisories](https://github.com/langchain-ai/langgraph/security/advisories): check affected versions before pinning one.
- [pi durable](https://earendil.com/posts/pi-durable/): strong restart handling and stored timers, but TypeScript and experimental.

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
- Persona switching and multi-agent patterns (LangChain, Deep Agents, Anthropic, OpenAI Agents SDK): see [research_notes/persona_switching_and_multi_agent.md](../research_notes/persona_switching_and_multi_agent.md), added 2026-11-24.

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

### Tool call guards and System 1 classifiers

- [safeagents](https://github.com/huggingface/safeagents) (Hugging Face, Apache 2.0): a local proxy between the agent and the model server that checks each tool call before the harness runs it.
  Read from its README and `src/safeagents/judge.py` on 2026-11-18.
  - Stage 1 blocks undeclared tools and URL hosts that appear nowhere in the conversation.
  - Stage 2 runs [atif-scan](https://github.com/huggingface/atif-scan) detectors; findings at `high` or above block.
  - Stage 3 sends suspicious calls to an optional judge on any OpenAI-compatible endpoint, which returns `allow` or `block` as JSON.
  - The judge sees the user's task, the call, and the findings, never the agent's reasoning or tool results, and it can only add blocks.
  - Clean calls never reach the judge, so a call type we care about needs a plugin detector to make it suspicious.
- [safeagents judge bench](https://huggingface.co/datasets/harness-hub/safeagents-judge-bench): 661 real tool calls from coding-agent runs, 536 labeled block and 125 allow, tagged `system-one`.
  It is a test set from another domain, not training data for ours.
- [Llama Prompt Guard 2 22M](https://huggingface.co/meta-llama/Llama-Prompt-Guard-2-22M): a DeBERTa-xsmall classifier for prompt injection and jailbreaks.
  Meta reports 88.7% attack prevention at 19 ms for the 22M model and 97.5% for the 86M model, and says fine-tuning on your own data gives the best results.
- [LlamaFirewall](https://arxiv.org/html/2505.03574v1) pairs Prompt Guard with a separate auditor, so Meta treats the classifier as one layer, not the whole defense.
- [Tokenization Confusion](https://specterops.io/blog/2025/06/03/tokenization-confusion/): crafted tokenization can make Prompt Guard misclassify malicious prompts.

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

## Not started

- Interface: Slack or Discord bot
- Blackboard API access
- Docker sandbox
- Compaction and context management
