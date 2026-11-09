# Scheduler, trigger, and durability layer for an always on LLM agent

Scope note on sources. Read via fetch, in part or in full, as marked:

- Python asyncio "Coroutines and Tasks" docs: read, the relevant sections.
- LangGraph Persistence page and Checkpointers page (docs.langchain.com): read. The Durable execution page (`/oss/python/langgraph/durable-execution.md`) was fetched, but the fetch returned only overview content. Its durability modes section is known only from search result snippets and a partial GitHub docs diff (PR 1567). Its sections on determinism, tasks, and where a resumed run restarts could not be retrieved. `/oss/python/durable-execution` returned 404, and the old `langchain-ai.github.io` URL returned only a redirect stub.
- APScheduler 3.x user guide: read.
- systemd.timer man page and Docker "Start containers automatically" page: read, the relevant sections.
- Temporal: AI cookbook index, the "agentic loop with Claude" recipe, the Workflow Execution page, and the Activities page: read, the relevant sections. The Schedules and determinism constraint pages were not fetched.
- Always On Agents survey (arXiv 2606.30306v1, HTML): characters 0 to 200,000 of about 417,000 were read through a summarizing fetch. Sections 5.6 onward, which include the full AOEP-v0 chapter (Sec. 9) and Sec. 11.4, were not read. AOEP-v0 detail beyond the abstract and contributions list is therefore missing.
- Stanford CS146S lecture (YouTube L1OBRtfPS34): no transcript or description could be retrieved from YouTube. Only a secondary blog post and a search summary were read.
- Celery beat: not researched. No source was fetched.

## Can asyncio be the scheduler, and what breaks if the process crashes mid task?

### Takeaway
asyncio can drive timing and concurrency inside one running process: sleep loops, TaskGroup, timeouts, and cancellation. It keeps nothing outside memory, though. It has no persistence across restarts, no catch up of missed runs, no retries, and no coordination across processes. A crash mid task loses all in flight work unless an external store, such as the LangGraph checkpointer, recorded progress.

### Cited Findings
- `asyncio.sleep()` "always suspends the current task, allowing other tasks to run" - [Python docs, asyncio tasks](https://docs.python.org/3/library/asyncio-task.html)
- Task references: "The event loop only keeps weak references to tasks. A task that isn't referenced elsewhere may get garbage collected at any time, even before it's done." Fire and forget tasks whose exceptions are never retrieved only log "Task exception was never retrieved". The docs point to `TaskGroup` as the safer option, since it "keeps a strong reference to each task, awaits them and propagates their exceptions" - [Python docs](https://docs.python.org/3/library/asyncio-task.html)
- TaskGroup (added in 3.11): "The first time any of the tasks belonging to the group fails with an exception other than asyncio.CancelledError, the remaining tasks in the group are cancelled." The failures are then raised together as an `ExceptionGroup` - [Python docs](https://docs.python.org/3/library/asyncio-task.html)
- `asyncio.timeout()` (added in 3.11) cancels the task when time runs out and turns the `CancelledError` into a `TimeoutError`, which "can only be caught outside of the context manager" - [Python docs](https://docs.python.org/3/library/asyncio-task.html)
- Cancellation: coroutines should use `try/finally` for cleanup, and a caught `CancelledError` "should generally be propagated when clean up is complete". Suppressing it "is not common and is actively discouraged" and requires `uncancel()` - [Python docs](https://docs.python.org/3/library/asyncio-task.html)
- `asyncio.shield()` protects an inner task from the caller's cancellation, but "its caller is still cancelled" - [Python docs](https://docs.python.org/3/library/asyncio-task.html)
- For contrast, an in memory store loses everything on restart. LangGraph's docs say of `InMemorySaver`: "When the process restarts, all checkpoints are lost" - [LangGraph Persistence](https://docs.langchain.com/oss/python/langgraph/persistence). APScheduler's default job store "simply keeps the jobs in memory" - [APScheduler 3.x user guide](https://apscheduler.readthedocs.io/en/3.x/userguide.html)

### Inferences
- The asyncio docs say nothing about persistence, missed runs, or retries because asyncio provides none of them. A `while True: await asyncio.sleep(...)` nightly loop that is down at 02:00 skips that night silently. After a restart its timing restarts from boot, not from the wall clock schedule, unless the code computes the next fire time itself.
- What a crash mid task breaks: the in flight coroutine's local state, any partial LLM output, and the memory of which tool calls already ran. If the process dies after a side effect (a sandbox command, a file write, a message sent) but before progress is recorded, a naive restart runs that side effect again. Durability has to come from an external store; asyncio only supplies the in process concurrency.
- Useful roles for asyncio here: the event loop under an async LangGraph runner (`ainvoke` / `astream`), timeouts around LLM and tool calls, a TaskGroup holding concurrent sub agents, and clean shutdown on SIGTERM so the checkpointer can flush. Whether a sleep loop is an adequate trigger is a separate question. It is adequate only if a durable record, such as a last run timestamp in the database, lets the loop catch up after a restart.

### Gaps
- No source states outright that asyncio lacks persistence or retries. That point follows from what the docs describe rather than from an explicit statement.

## How asyncio combines with the LangGraph checkpointer, and what LangGraph persistence and durable execution guarantee

### Takeaway
A LangGraph graph compiled with a persistent checkpointer (SQLite for development, Postgres for production) and run under a fixed `thread_id` writes a checkpoint at each super step boundary. After a crash it can resume from the last saved checkpoint, and pending writes from nodes that finished in the failed step are kept. How much survives depends on the durability mode: `exit` saves nothing mid run, `async` can lose the last write in a crash, and `sync` saves before each next step. Replay re-runs every node after the checkpoint, LLM calls included, so side effects in those nodes can run twice.

### Cited Findings
- Checkpointers "persist a thread's graph state as checkpoints" and provide thread scoped memory for "conversation continuity, human in the loop workflows, time travel, and fault tolerance". You compile with a checkpointer and pass `{"configurable": {"thread_id": "..."}}` - [LangGraph Persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- "LangGraph creates a checkpoint at each super step boundary." Per node outputs are written as task entries as each node finishes, and the full snapshot is committed when the super step completes - [LangGraph Checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers.md)
- Pending writes: when a node fails, "LangGraph stores pending checkpoint writes from any other nodes that completed successfully at that super step." Resuming from that step avoids re-running those nodes - [LangGraph Checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers.md)
- Replay "re-executes steps from a prior checkpoint". Nodes before it are skipped, and nodes after it run again, "including LLM calls and interrupts". A run can resume only from a super step boundary - [LangGraph Checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers.md)
- `get_state` returns a `StateSnapshot`, optionally for a given `checkpoint_id`. `get_state_history` lists checkpoints, most recent first. `update_state` "creates a new checkpoint with the updated values - it does not modify the original checkpoint" - [LangGraph Checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers.md)
- Libraries: `langgraph-checkpoint-sqlite` (for experimentation and local workflows, async variant `AsyncSqliteSaver`) and `langgraph-checkpoint-postgres` (for production, async variant `AsyncPostgresSaver`). Both are installed separately - [LangGraph Checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers.md). The Persistence page recommends a persistent checkpointer for production and calls SqliteSaver "Local file based storage for development". It says to call `checkpointer.setup()` and to keep `thread_id` under 255 characters on Postgres - [LangGraph Persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- Checkpoints pile up over long conversations. The docs recommend pruning, for example a cron job that deletes checkpoints older than N days - [LangGraph Persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- Encryption is optional: pass an `EncryptedSerializer` as `serde`. The default `JsonPlusSerializer` can fall back to pickle - [LangGraph Checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers.md)
- Durability modes, from search result snippets of the official page and not a full read. `exit` writes checkpoints only when a run ends (success, error, or interrupt), so a mid run crash cannot be recovered. `async` writes in the background while the next step runs, with "a small risk" of lost checkpoints if the process crashes. `sync` saves each checkpoint before the next step starts. The mode is passed as `durability=` on `invoke` / `stream`, the allowed values are `Literal['sync', 'async', 'exit']`, and the parameter replaced `checkpoint_during` in v0.6.0 - [LangGraph Durable execution](https://docs.langchain.com/oss/python/langgraph/durable-execution); [LangGraph reference, Durability](https://reference.langchain.com/python/langgraph/types/Durability)
- A docs diff confirms that under `exit` "you cannot recover from mid execution failures or interrupt the graph execution", and that "A higher durability mode adds more overhead". The same page says to structure code "using tasks" to avoid replay problems, but that section was not visible - [langchain-ai/docs PR 1567](https://github.com/langchain-ai/docs/pull/1567)

### Inferences
- Combined pattern for this project: an asyncio process (or a cron or systemd job that starts one) opens an `AsyncPostgresSaver` or `AsyncSqliteSaver`. It gives each routine run a deterministic `thread_id`, for example `nightly-improve-2026-11-12`, and runs `await graph.ainvoke(input, config, durability="sync")`. On startup it lists threads whose latest checkpoint is unfinished and resumes each one under the same `thread_id`. This is the standard LangGraph resume idiom, but the exact resume call (invoking with `None` input) was not confirmed from a fetched page.
- The guarantee is "resume from the last saved super step boundary", not exactly once. A node that crashes partway through runs again from its start on resume, so a node that both runs a sandbox command and then crashes will run the command again. That calls for small nodes with one side effect each, plus idempotency keys (see the idempotency section).
- `sync` mode is the right default here. The agent is not throughput bound, and what matters for grading is that it can show recovery.
- The checkpointer is itself a large part of the survey's "temporal accountability" requirement, discussed below. `get_state_history` already records "what it knew, when", and a fork via `update_state` keeps the original checkpoint, which gives the project a ready made internal state rollback.

### Gaps
- LangGraph's own wording on determinism, on wrapping side effects in `@task`, on idempotency, and on whether a resumed run restarts at the start of the interrupted node could not be fetched. The durable execution page returned overview text, one URL returned 404, and the GitHub diff was partial. Verify by reading https://docs.langchain.com/oss/python/langgraph/durable-execution in a browser.
- The behavior of SQLite under concurrent writers, for example a scheduler process and a chat process using one file, was not researched.

## Alternatives and their costs: APScheduler, cron or systemd, Docker restart, Celery beat, Temporal. What is the smallest reliable option?

### Takeaway
The smallest reliable stack for two students is a Docker container with `restart: unless-stopped`, running one async Python process. That process uses APScheduler 3.x `AsyncIOScheduler` with a SQLAlchemy job store, which handles persistent schedules and coalesced missed runs, plus LangGraph's Postgres or SQLite checkpointer for resuming interrupted runs. A systemd timer with `Persistent=true` is an equally small option if the agent runs on a plain VM. Temporal gives the strongest guarantees but adds a server and a programming model to learn, which is a risky spend of the 6 week budget.

### Cited Findings
- APScheduler job stores: the default keeps jobs in memory. "SQLAlchemyJobStore on a PostgreSQL backend is the recommended choice due to its strong data integrity protection." `AsyncIOScheduler` is the one to "use if your application uses the asyncio module" - [APScheduler 3.x user guide](https://apscheduler.readthedocs.io/en/3.x/userguide.html)
- APScheduler missed runs: a run time that passes while the scheduler is down is "misfired" and checked against `misfire_grace_time`, which "can lead into the job being executed several times in succession". Coalescing will "roll all these missed executions into one". By default, "only one instance of each job is allowed to be run at the same time" (`max_instances`) - [APScheduler 3.x user guide](https://apscheduler.readthedocs.io/en/3.x/userguide.html)
- APScheduler warning: "Job stores must never be shared between schedulers" - [APScheduler 3.x user guide](https://apscheduler.readthedocs.io/en/3.x/userguide.html)
- systemd timers: `OnCalendar=` defines wall clock timers. With `Persistent=` true, "the service unit is triggered immediately if it would have been triggered at least once during the time when the timer was inactive", which is "useful to catch up on missed runs". The default is false. If the service is still running when the timer fires, "it is not restarted, but simply left running", and "There is no concept of spawning new service instances". `RandomizedDelaySec=` adds jitter - [systemd.timer man page](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html)
- Docker restart policies: `no` (the default), `on-failure[:max-retries]` (restarts on a non zero exit), `always`, and `unless-stopped` (like `always`, but not restarted once stopped, even after the daemon restarts). A policy takes effect only after the container has stayed up for 10 seconds. Restart policies apply to containers, not Swarm services - [Docker docs](https://docs.docker.com/engine/containers/start-containers-automatically/)
- Temporal guarantees: a Workflow Execution runs "effectively once and to completion - whether your code executes for seconds or years", and "If a failure occurs, the Workflow Execution picks up where the last recorded event occurred in the Event History". On replay, commands are checked against the Event History - [Temporal, Workflow Execution](https://docs.temporal.io/workflow-execution.md)
- Temporal Activities: "If an Activity attempt fails, it is automatically retried using its Retry Policy." Temporal recommends that an Activity "be idempotent, so retries can be processed without duplicate side effects" - [Temporal, Activities](https://docs.temporal.io/activities.md)
- Temporal's AI guidance: in the Claude agentic loop recipe, "invoking Claude and invoking any functions/tools are done within a Temporal Activity". The Anthropic client uses `max_retries=0` because "Retries are handled by Temporal". Non retryable HTTP errors (400, 401, 403, 404, 422) become a non retryable `ApplicationError`. Activities use a 30 second `start_to_close_timeout`. It needs a Temporal Service (default `localhost:7233`, UI at `localhost:8233`, or Temporal Cloud), a Worker process, and a starter client - [Temporal cookbook, agentic loop with Claude](https://docs.temporal.io/ai/cookbook/agentic-loop-tool-call-claude-python.md)
- The Temporal AI cookbook has recipes for the OpenAI Agents SDK, Google ADK ("every LLM call and every I/O tool call runs as a durable activity"), Strands, human in the loop via Signals, and a claim check pattern that offloads large payloads to S3. The index page does not mention LangGraph - [Temporal AI cookbook](https://docs.temporal.io/ai-cookbook)

### Inferences
- Comparison for this project:
  - **Plain asyncio loop.** Zero dependencies, but it misses runs and loses its schedule on restart. Acceptable only with a hand rolled "last run" record.
  - **APScheduler 3.x with a SQLAlchemy store.** One library, lives inside the asyncio process, and handles persistence, misfires, coalescing, and no overlap. Cost: one scheduler process per job store, so no horizontal scaling. That is fine for this project.
  - **cron or systemd timer.** Zero code. systemd's `Persistent=` catches up and it never overlaps runs. Plain cron has no catch up feature per the sources read, but this was not verified. Cost: it only fits a VM, needs separate logging, and runs outside the agent process, so each run cold starts and the job cannot share in process state.
  - **Docker restart policy.** Not a scheduler. It is the process supervisor that pairs with any of the above, and `unless-stopped` covers crash and reboot.
  - **Celery beat.** Needs a broker (Redis or RabbitMQ) plus worker and beat processes, which is more infrastructure than the project needs. This is not sourced; see Gaps.
  - **Temporal.** Best guarantees: durable timers, retries, and an event history that already works as an audit log. Costs: a server to run, workflow determinism rules, and no LangGraph recipe in the cookbook. The team would either replace LangGraph's control loop or nest graph calls inside Activities, which duplicates durability and splits the state into two places.
- Recommendation: a Docker container (`unless-stopped`) running one asyncio process with an APScheduler `AsyncIOScheduler` (SQLAlchemy job store, `coalesce=True`, a sensible `misfire_grace_time`, `max_instances=1`) and a LangGraph `AsyncPostgresSaver` with `durability="sync"`. Postgres can also hold the job store, the telemetry tables, and an idempotency ledger. SQLite with `AsyncSqliteSaver` is an acceptable simplification if the project stays single process. Temporal belongs in the report as the "what we would use at scale" alternative.
- The choice is easy to reverse. Triggers only call `run_routine(name)`, so swapping APScheduler for systemd or Temporal later touches only the trigger layer, provided the graph does not depend on the scheduler.

### Gaps
- Celery beat: not researched. Its persistence of schedule state and its broker needs are unsourced here.
- APScheduler 4.x, which has a different API, was not checked. The notes cover 3.x only, and the team should pin `apscheduler<4` or verify.
- Temporal Schedules and its determinism constraint pages were not fetched, nor was any Temporal and LangGraph integration beyond the cookbook index.
- Plain cron's lack of catch up was not verified from a source.

## Always On Agents survey: state, recovery, rollback, permissions over time, AOEP-v0, and obligations for the project

### Takeaway
The survey treats always on agents as persistent state systems. What makes an agent always on is persistence, not running all the time, so a nightly routine agent qualifies. It asks that every piece of state be governed for authority, scope, provenance, and recoverability, and it finds rollback and permission revocation almost absent from current systems. AOEP-v0 is a pilot evaluation contract that scores state mutation and recovery obligations from an event stream plus state snapshots. Its field level schema was not read.

### Cited Findings
- Bibliographic: "Always On Agents: A Survey of Persistent Memory, State, and Governance in LLM Agents", Tianyu Ding, Aditya Nannapaneni, Bingfan Liu, Ling Zhang. arXiv:2606.30306v1 [cs.MA], 29 Jun 2026. The corpus is 435 coded works, "a scoped map rather than an exhaustive census" - [arXiv HTML](https://arxiv.org/html/2606.30306v1)
- Definition (Sec. 2.1): the defining property is persistence, not continuous execution. An agent that runs once a day can be always on, while a continuously running agent that resets its state is episodic. The three conditions are persistent identity across sessions or restarts, agent owned mutable durable state, and use of that state for later action ("unread state is inert"). The paper adds a fourth obligation, temporal accountability: the system should be able to "record what it knew, when it knew it, why it acted" - [arXiv HTML](https://arxiv.org/html/2606.30306v1)
- Six axes per state item: authority, scope, mutability, provenance, recoverability, and actionability. Five invariants: authority monotonicity, scope non expansion, deletion propagation, provenance preservation, and rollback traceability. Lifecycle transitions: write, validate, organize, retrieve, act, update, forget, audit, and rollback, each treated as a typed transition with checkable obligations - [arXiv HTML](https://arxiv.org/html/2606.30306v1)
- Governance gaps: authority is the rarest axis (72 of 435 works), only 27 works expose any rollback mechanism, and "none in the corpus reports recovery success or cost after corruption" (Sec. 1.1) - [arXiv HTML](https://arxiv.org/html/2606.30306v1)
- Rollback (Sec. 4.3.4) is "the rarest capability". The survey separates internal state rollback, workflow compensation, and external effect rollback, the last being the rarest. AppWorld and τ-bench do not score rollback - [arXiv HTML](https://arxiv.org/html/2606.30306v1)
- Trigger state (Sec. 2.5, 3.2.5): "a trigger condition is a stored item with authority, scope, and provenance like any other". A trigger is "an executable commitment to act under a condition". Its failure modes are intrusion and missed help, and trigger calibration is among the least measured areas - [arXiv HTML](https://arxiv.org/html/2606.30306v1)
- Permissions over time (Sec. 3.2.2): the failure modes are privilege drift and cross user leakage. "The corpus has mechanisms to grant and check permission but almost none to revoke it dynamically", and few systems age permissions out. The paper's examples include a cached credential that grants access long after it was meant to lapse, and an expired permission that still licenses a tool call, which it calls an authority monotonicity failure - [arXiv HTML](https://arxiv.org/html/2606.30306v1)
- Credentials and the crash recovery hazard (Sec. 3.2.6): credentials are usually treated as configuration rather than governed state. Citing ACR-Fence, the survey says that after a checkpoint restore, regenerated requests can resurrect consumed authority and "duplicate irreversible side effects unless the effects are recorded and replayed". Table 6 (Sec. 2.2) lists idempotency, ownership, permission epochs, and compensation as requirements for shared workspace and credentialed tool agents. SagaLLM style compensation is cited for resuming interrupted workflows (Sec. 3.2.1) - [arXiv HTML](https://arxiv.org/html/2606.30306v1)
- OS abstractions (Sec. 4.4): OS style checkpoint and restore primitives are what rollback would need, but they govern resource correctness rather than state correctness. Offline consolidation during idle time is framed as scheduling the organize stage, which is close to the project's nightly self improvement job - [arXiv HTML](https://arxiv.org/html/2606.30306v1)
- AOEP-v0: "a pilot evaluation contract that makes these governance requirements concrete by scoring state mutation and recovery obligations rather than answer quality alone". Its parts are an event stream and snapshot schema, worked episodes, a validator design, and a pilot harness. Its subsections are 9.2 "Protocol: event stream and state snapshot", 9.3 "Deterministic coverage scorecard", 9.4 "Pilot harness", and 9.5 "Robustness". The authors call it preliminary and say "a required ablation before stronger claims" is needed (Sec. 9.6) - [arXiv HTML](https://arxiv.org/html/2606.30306v1)

### Inferences
Concrete obligations the project could meet, mapped to the stack recommended above:
1. **Persistent identity and recoverability.** A fixed agent id and per routine `thread_id`s in a persistent checkpointer, plus a demonstrated kill and resume test.
2. **Temporal accountability.** An append only event log in Postgres (timestamp, routine, thread_id, checkpoint_id, tool call, inputs hash, result, why) alongside the checkpoint history. Shaping it as "event stream plus state snapshots" would mirror AOEP-v0's protocol and could support a small self scored coverage table.
3. **Triggers as governed state.** Store each scheduled routine with an owner, a scope (which tools and paths it may touch), a created or approved timestamp, and an expiry. The APScheduler job store holds when a routine runs; a small table beside it would hold its authority.
4. **Authority monotonicity and revocation.** The nightly self improvement job must not widen its own permissions. Give tool permissions an expiry or epoch and check them at call time, not only at schedule time.
5. **Rollback traceability.** Internal state rollback via LangGraph checkpoint forks (`update_state` keeps the original). For external effects (sandbox writes), record compensation or keep changes inside a disposable container or volume snapshot. Say plainly in the report that external effect rollback is partial.
6. **No resurrected side effects after restore.** This is the ACR-Fence hazard. Before any side effecting tool runs on resume, check the idempotency ledger (next section).
7. **Deletion propagation.** If PII is redacted from memory, it must also be removed from checkpoints and logs. Checkpoint encryption (`EncryptedSerializer`) and pruning help.

### Gaps
- Sections 5.6 to the end (about 217,000 characters) were not read, including the AOEP-v0 schema fields, scorecard items, and Sec. 11.4 "authority scoped rollback". The obligations above that reference AOEP are inferred from section titles and the abstract, not from the protocol text.
- The ACR-Fence and SagaLLM primary papers were not read. They are known only through the survey.

## Stanford CS146S lecture "How always on agents work"

### Takeaway
No transcript or YouTube description could be retrieved. Secondary sources say it is a 45 minute talk by Lee Robinson on the architecture behind Grok Bot style persistent agents. It covers harness engineering, context engineering for long running tasks, and, per one podcast summary, a thin client and thick server design that allows background operation and crash recovery.

### Cited Findings
- The YouTube page gave only the title "Stanford CS146S: How always on agents work". The channel, date, description, and transcript were not in the fetched content - [YouTube](https://www.youtube.com/watch?v=L1OBRtfPS34)
- Lifeboat blog post (Oct 16, 2026): the speaker is Lee Robinson ("formerly of Vercel and Cursor", now on SpaceX's AI team). Topics are the model changes that made always on agents possible, the architecture behind persistent agents, harness engineering, context engineering for long running tasks, and where architectures are heading. The post's central point is "An AI agent is more than a model." It does not discuss crash recovery, scheduling, sandboxes, or durability - [Lifeboat](https://lifeboat.com/blog/2026/10/stanford-cs146s-how-always-on-agents-work)
- A search engine summary said a podcast summary describes a "thin client/thick server architecture" enabling background operation, crash recovery, and independent operation, and that a Chinese language write up mentions server design, sandboxes, memory, and dynamic tool discovery. These pages were not opened - [Podwise](https://podwise.ai/podcasts/11428); [woshipm.com](https://www.woshipm.com/ai/6481263.html)

### Inferences
- If the thin client and thick server framing holds, it matches the recommendation above: the agent's loop, scheduler, and state live server side in the container, and chat or CLI clients are disposable.

### Gaps
- No primary transcript. Watching the lecture, or pulling captions with a tool such as `yt-dlp --write-auto-subs`, would be needed to cite anything specific about scheduling or recovery.

## Idempotency, at least once versus exactly once side effects, and state consistency

### Takeaway
Every option above gives at most "resume or retry from the last record", which means a side effect that ran just before a crash may run again: at least once. Exactly once has to be built by the application. Give each side effecting tool call a deterministic idempotency key and record its result in the same database as the checkpoints, so a resumed run returns the recorded result instead of running the call again. At this scale a single Postgres or SQLite database, with no replicas, keeps checkpoints, schedules, and the ledger consistent with each other.

### Cited Findings
- Temporal retries failed Activities automatically and recommends Activities "be idempotent, so retries can be processed without duplicate side effects" - [Temporal, Activities](https://docs.temporal.io/activities.md)
- LangGraph replay re-runs nodes after the checkpoint "including LLM calls", and resumption happens at super step boundaries. Completed sibling nodes' pending writes are kept, so those siblings are not re-run - [LangGraph Checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers.md)
- Under LangGraph `async` durability there is "a small risk" of an unwritten checkpoint after a crash, and under `exit` a mid run crash is not recoverable - [LangGraph Durable execution](https://docs.langchain.com/oss/python/langgraph/durable-execution) (from search snippets)
- APScheduler can run a misfired job "several times in succession" unless coalescing is on - [APScheduler 3.x user guide](https://apscheduler.readthedocs.io/en/3.x/userguide.html)
- The survey names the restore hazard: regenerated requests after a checkpoint restore can "duplicate irreversible side effects unless the effects are recorded and replayed" (ACR-Fence, Sec. 3.2.6). It lists idempotency and permission epochs as requirements (Table 6) - [arXiv HTML](https://arxiv.org/html/2606.30306v1)
- APScheduler: "Job stores must never be shared between schedulers" - [APScheduler 3.x user guide](https://apscheduler.readthedocs.io/en/3.x/userguide.html)

### Inferences
- Practical design:
  - Key each side effect as `hash(thread_id, node_name, step, tool_name, canonical_args)`.
  - Before running, check `tool_effects(key)`. If a row exists with status `done`, return its stored result.
  - Otherwise insert a `started` row, run the tool, then mark it `done` with the result. A `started` row with no `done` row, found after a crash, means "maybe ran". For sandbox commands, prefer commands that are naturally idempotent, such as writing to a path named by the key or running in a fresh container, or flag the case for human review.
  - Keep one side effect per node so replay granularity matches effect granularity.
- LLM calls are not idempotent (output varies), but they have no external side effects. Re-running them on resume costs money but is safe, so the ledger only needs to cover tools that touch the world.
- Consistency: put the checkpointer, the APScheduler job store, the event log, and the idempotency ledger in one database, so a single transaction or ordering covers them. Run one scheduler process (as APScheduler requires), and do not use read replicas. Replicas and multi worker setups are where at least once versus exactly once gets hard, and nothing in this project's scope needs them.
- Honest feasibility for two students in about 6 weeks: the recommended stack is about one library (APScheduler) and two packages the team likely already has (a LangGraph checkpointer and SQLAlchemy). The ledger and the kill and resume demo are a few days of work. Temporal, multi worker scheduling, and external effect rollback beyond container snapshots are out of scope and should be named as future work.

### Gaps
- No source on how LangGraph's `interrupt` and human in the loop resume interacts with side effects inside the interrupted node. This was not retrieved.
- No measured numbers for checkpoint overhead under `sync` versus `async` mode were found.
