# One database makes the agent durable

The sources Joseph gathered support a small, buildable stack for the DATA 305 always on agent, and the key proposal is to anchor everything on one Postgres (or SQLite) database rather than on the scheduler.
In that proposal, one Python asyncio process runs inside a Docker container with a restart policy, uses APScheduler 3.x to fire routines, and runs a LangChain or Deep Agents harness compiled with a persistent LangGraph checkpointer in `sync` durability mode.
The same database holds the checkpoints, the schedule, an append only activity log, an idempotency ledger for side effects, and a versioned playbook that a nightly, ACE style reflection job proposes edits to through a Pydantic gate.
Asyncio can be the clock, but it cannot be the memory: it keeps nothing across a crash, catches up no missed runs, and retries nothing, so durability has to come from the checkpointer and the ledger.
Three findings change the current plan in `docs/brainstorm.md`.
Laya is not a PII model but a general "typed decision" classifier that is near chance zero shot, so runtime PII redaction is better served by LangChain's `PIIMiddleware` with a Presidio detector.
A real Docker sandbox likely forces hosting onto a plain VM, because platform hosts such as Railway usually cannot run a Docker daemon.
And LangSmith's free tier keeps base traces only 14 days, so November traces will be gone by the Dec 8 deadline unless they are exported.
Every design choice below is a proposal for Joseph and Nico to decide on, and several rest on sources read only through abstracts, search snippets, or summarizing fetches, which each section flags.

## How deep each source was read

The research notes come from five parallel investigations run on 2026-10-29, and every web page passed through a fetch tool that returns a model summary rather than raw text.
That matters for exact API names and numbers, which should be spot checked against the original pages before they go into graded work.

| Source | Depth |
| --- | --- |
| LangChain agents, built in middleware, guardrails, tools, structured output, human in the loop, multi agent pages | Read through summaries |
| LangGraph persistence, checkpointers, memory pages | Read through summaries; the durable execution page returned only overview text, so its durability modes come from search snippets and a partial GitHub docs diff |
| Deep Agents overview, sub agents, sandboxes | Read through summaries; the sub agents page was cut off at 100,000 of 105,078 characters |
| Pydantic get started, models, strict mode, validators, TypeAdapter, JSON Schema, `pydantic-settings` | Read through summaries; the settings page was cut off at 100,000 of 126,658 characters |
| Always On Agents survey (arXiv 2606.30306) | Characters 0 to 200,000 and 250,000 to 350,000 of about 417,000; the AOEP-v0 chapter (Sec. 9) and Sec. 11.4 were not read |
| ACE paper and repo | About the first 100,000 of 131,009 characters; the appendix prompts were not read |
| Python asyncio, APScheduler 3.x, systemd.timer, Docker restart policies, Temporal pages | Relevant sections read |
| RSIHub, Trajectory2Gym, GBC, AdaCoM, MemAct, AgeMem, tau bench, CaMeL, Qi et al., ABC, DP survey | Abstract only |
| AgentDojo, InjecAgent | Paper pages read; one AgentDojo summary is secondary |
| Laya model card, Presidio, gVisor, Firecracker, Docker engine security, OWASP LLM01 | Read through summaries |
| Stanford CS146S talk | Could not be fetched; known only from a Chinese language write up, a Digg repost of the chapter list, and a blog post |
| Smithers orchestration patterns | Page loaded but showed no pattern names; the archive copy could not be fetched |
| Celery beat, LangSmith pricing for tracing tiers beyond the pricing page, Slack and Discord bot limits, cloud secrets managers, Docker hardening flag pages | Not fetched |

One oddity is worth knowing.
The summarizer reported that two pydantic.dev pages contained embedded instructions for agents to append query parameters to URLs, and it ignored them; this was not verified against the raw pages.

## Ten components, each with a documented default

Each component below gives a proposal, the alternatives, the sources, and the open questions.
The proposals fit together as one stack, and the edge list in a later section shows how.

### Interface: a chat bot for push, a read only page for history

**Proposal.**
One push channel, a Discord or Slack bot (Telegram also fits), carries notifications, approvals by reaction, and `/pause`, `/stop`, and `/status` commands.
A read only web page (Streamlit, or LangChain's Agent Chat UI) renders the activity log from the same database, so both views share one source of truth.
The CS146S write up describes the Grok bot's client side as a single "send to user" tool, with shell, files, and browsing on the server, and with irreversible actions such as sending email going through a draft the user approves, sometimes with just an emoji reaction ([woshipm write up](https://www.woshipm.com/ai/6481263.html)).
In that design a user's message interrupts the current loop immediately while routine messages queue and batch ([woshipm write up](https://www.woshipm.com/ai/6481263.html)).
A correction such as "don't do X again" would be written to a visible, editable user rules memory injected into every prompt, which serves the survey's demand that stored state be governable ([Always On Agents survey](https://arxiv.org/abs/2606.30306)).

**Alternatives.**
Agent Chat UI handles LangGraph `interrupt` review and editing with near zero UI code, but it is a chat window rather than a notification channel, so it suits a developer and demo console ([Agent Chat UI demo](https://langgraph-chatui.static.hf.space/)).
Streamlit or Gradio give the fastest custom dashboard in pure Python but are weak for push notifications.
An email digest suits a nightly summary but makes approvals fragile.
A CLI serves only the developers.
A public Grok style bot carries the largest injection surface and depends on a platform API.

**Sources.**
The woshipm write up of the CS146S talk, the Agent Chat UI demo, and the LangChain `interrupt` changelog, which says an interrupt saves state in the persistence layer and resumes on the same thread through a `Command` ([LangChain changelog](https://changelog.langchain.com/announcements/interrupt-simplifying-human-in-the-loop-agents)).

**Open questions.**
The talk details are secondhand, and a third party blog claims CS146S lectures have no official video, which conflicts with the team's YouTube link ([heyuan110](https://www.heyuan110.com/posts/ai/2026-09-11-cs146s-fall-2026-follow-along/)); one of the team should watch it before citing it.
Bot rate limits and terms were not fetched.
A Slack bot in a university workspace may need admin approval.
How a scheduled run paused on an interrupt surfaces in the bot was not found in the docs.

### Scheduler and triggers: APScheduler inside the asyncio process

**Proposal.**
A Docker container with `restart: unless-stopped` runs one asyncio process, which hosts an APScheduler 3.x `AsyncIOScheduler` with a SQLAlchemy job store, `coalesce=True`, a sensible `misfire_grace_time`, and `max_instances=1`.
APScheduler's guide calls the SQLAlchemy store on Postgres "the recommended choice due to its strong data integrity protection", says coalescing will "roll all these missed executions into one", and allows one instance of a job at a time by default ([APScheduler 3.x user guide](https://apscheduler.readthedocs.io/en/3.x/userguide.html)).
Each trigger calls only `run_routine(name)`, so swapping the scheduler later touches one layer.
A cheap code check before the model call ("any new events since last run?") turns most idle wakes into zero cost.
Following the survey, each trigger is stored as governed state with an owner, a scope of tools and paths, an approval time, and an expiry, because "a trigger condition is a stored item with authority, scope, and provenance like any other" ([Always On Agents survey](https://arxiv.org/html/2606.30306v1)).

**Alternatives.**
A plain asyncio sleep loop needs no dependency but silently skips missed runs (see the next section).
A systemd timer with `Persistent=true` catches up missed runs and never overlaps them, which makes it equally small on a plain VM, but it cold starts each run outside the agent process ([systemd.timer man page](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html)).
Temporal gives the strongest guarantee, a workflow that runs "effectively once and to completion", plus automatic Activity retries, at the cost of a server, a worker, determinism rules, and no LangGraph recipe in its AI cookbook ([Temporal Workflow Execution](https://docs.temporal.io/workflow-execution.md); [Temporal AI cookbook](https://docs.temporal.io/ai-cookbook)).
The Grok bot reportedly uses Temporal so a crash "continues directly from step three" ([woshipm write up](https://www.woshipm.com/ai/6481263.html)), which makes Temporal the honest "at scale" answer for the write up.
Celery beat needs a broker plus worker and beat processes, but no Celery source was fetched.
LangSmith Deployment lists cron scheduling, but the pricing page does not say which plans include it ([LangChain pricing](https://www.langchain.com/pricing)).

**Sources.**
APScheduler 3.x guide, systemd.timer man page, Docker restart policies, Temporal pages, and the Always On Agents survey.

**Open questions.**
APScheduler 4.x has a different API and was not checked, so the proposal is to pin `apscheduler<4` or verify.
APScheduler warns that "Job stores must never be shared between schedulers", which rules out running two scheduler processes ([APScheduler 3.x user guide](https://apscheduler.readthedocs.io/en/3.x/userguide.html)).
Plain cron's lack of catch up was not verified from a source.
The trigger set itself depends on the persona, which is still undecided.

### Agent harness and sub agents: Deep Agents, with a fixed workflow for the nightly path

**Proposal.**
Build the interactive agent on `create_deep_agent`, LangChain's prebuilt harness, which ships a virtual filesystem, a `task` tool for sub agents, `AGENTS.md` long term memory, path `permissions=`, and `interrupt_on` ([Deep Agents overview](https://docs.langchain.com/oss/python/deepagents/overview)).
That is the closest documented match to "ready built with tools and sub agents".
Start with one main agent and two sub agents, for example a researcher with web tools and an executor with the sandbox, because LangChain's own multi agent page says a single agent with the right tools often matches a multi agent setup ([LangChain multi agent](https://docs.langchain.com/oss/python/langchain/multi-agent)).
Sub agents run in `isolated` mode by default and return only their final result, which the docs call the main reason to use them; a sub agent's `tools` list replaces inherited tools entirely ([Deep Agents subagents](https://docs.langchain.com/oss/python/deepagents/subagents)).
Give each sub agent a `response_format` so its result reaches the parent as JSON (`deepagents>=0.5.3`), which the parent validates with Pydantic.
Run the nightly self improvement job as a separate deterministic LangGraph workflow, the docs' "Custom workflow" pattern, rather than as a free running agent, so the unattended path stays bounded.
The middleware list carries most cross cutting behavior: `SummarizationMiddleware` or `ContextEditingMiddleware` for long threads, `PIIMiddleware`, `ModelRetryMiddleware`, `ToolRetryMiddleware` and `ToolErrorMiddleware` for faults, `ModelCallLimitMiddleware` and `ToolCallLimitMiddleware` so an unattended run cannot loop forever, and `HumanInTheLoopMiddleware` on risky tools ([Built in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in)).

**Alternatives.**
Plain `create_agent` with the same middleware list is smaller and keeps the Docker shell path native, at the cost of wiring filesystem, sub agents, and memory by hand ([LangChain agents](https://docs.langchain.com/oss/python/langchain/agents)).
The other orchestration patterns, Handoffs, Skills, and Router, suit sequential user interaction, on demand prompts, and stateless classification respectively ([LangChain multi agent](https://docs.langchain.com/oss/python/langchain/multi-agent)).
The team's brainstorm mentions "PI durable potentially", which may mean the pi harness; no source on it was gathered.

**Sources.**
LangChain agents, built in middleware, and multi agent pages, and the Deep Agents overview and sub agents pages.

**Open questions.**
Several features need recent releases (`langchain>=1.3.14` for `ToolErrorMiddleware`, `deepagents>=0.7` for `delete`), so versions must be pinned.
The human in the loop page says `interrupt_mode` defaults to `"batched"`, while the middleware table summary did not state a default ([Human in the loop](https://docs.langchain.com/oss/python/langchain/human-in-the-loop)).
The async sub agents page, the `CompositeBackend` routing API, and the custom middleware hooks page were not fetched.
The Smithers pattern catalog could not be read.

### Tools: least privilege by tool list, not only by approval

**Proposal.**
Start with a small tool set: Deep Agents filesystem tools with writes denied on the playbook, config, and secrets paths; a sandbox shell with no network and no secrets; read only web search and fetch, with results PII filtered and treated as untrusted; and a playbook tool that accepts only a validated `PlaybookEdit`.
Calendar and email, if the persona needs them, split into read tools that run freely and write tools behind `interrupt_on` with `allowed_decisions=["approve","edit","reject"]` and a low `ToolCallLimitMiddleware` cap ([Human in the loop](https://docs.langchain.com/oss/python/langchain/human-in-the-loop); [Built in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in)).
Because no human can approve during the nightly run, that graph should simply not receive outward facing write tools.
Per run identity reaches tools through `ToolRuntime`, which is "hidden from the model" ([LangChain tools](https://docs.langchain.com/oss/python/langchain/tools)).
Every side effecting tool checks and records an idempotency ledger (see the memory section).

**Alternatives.**
Wrapping the sandbox, memory, and messaging tools as MCP servers separates tool code from the agent loop and adds a process boundary, at the cost of one more moving part per server; MCP is now hosted by the Linux Foundation's Agentic AI Foundation alongside AGENTS.md ([Linux Foundation press release](https://www.linuxfoundation.org/press/linux-foundation-announces-the-formation-of-the-agentic-ai-foundation?hsLang=en)).
The Grok bot reportedly sends only tool names in each message and loads full definitions on demand, which LangChain's `LLMToolSelectorMiddleware` approximates ([woshipm write up](https://www.woshipm.com/ai/6481263.html)).

**Sources.**
LangChain tools, built in middleware, human in the loop pages, Deep Agents sub agents page, and the Linux Foundation release.

**Open questions.**
No fetched source gave a canonical tool list for an always on assistant, so the list above is inference.
Calendar and email OAuth integration and scoping were not researched and are among the riskiest pieces for six weeks.
Third party MCP servers are a supply chain risk, so pinning versions and preferring servers the team writes is the safer default.

### Sandbox VM: the agent stays outside, the container holds no secrets

**Proposal.**
Run the agent process, with its API keys, outside the sandbox and call into a hardened Docker container per run, using gVisor's `runsc` runtime on a normal cloud VM.
gVisor runs a per sandbox userspace kernel that handles system calls instead of passing them to the host, integrates with Docker as an OCI runtime, and trades some syscall compatibility and speed for isolation ([gVisor docs](https://gvisor.dev/docs/)).
Docker's own security page says to "remove all capabilities except those explicitly required" and warns that control of the daemon amounts to root on the host, so the Docker socket must never be mounted into the sandbox ([Docker engine security](https://docs.docker.com/engine/security/)).
The proposed container profile is a non root user, `--cap-drop=ALL`, `no-new-privileges`, the default seccomp profile, a read only root with one writable work volume, memory, CPU, and PID limits, and `--network none` by default; these flags come from general Docker knowledge and still need citing from Docker's flag pages.
Deep Agents' sandbox guidance says "Never put secrets inside a sandbox", that sandboxes do not stop prompt injection, that an agent can exfiltrate over HTTP or DNS unless the network is blocked, and to "Treat everything produced inside the sandbox as untrusted input" ([Deep Agents sandboxes](https://docs.langchain.com/oss/python/deepagents/sandboxes)).
The documented core path is `ShellToolMiddleware` with `DockerExecutionPolicy`, which "Launches a separate Docker container for each agent run" ([Built in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in)).

**Alternatives.**
Deep Agents lists only hosted sandbox backends (LangSmith, Daytona, E2B, Modal, Runloop, Vercel, and others), with no local Docker backend ([Deep Agents sandboxes](https://docs.langchain.com/oss/python/deepagents/sandboxes)); a hosted backend avoids running Docker but changes the cost and trust model.
A custom `SandboxBackendProtocolV2` backend for Docker looks small, since providers implement one `execute()` method, but its signatures were not fetched.
Running the whole agent inside a container with a host execution policy is simpler but puts keys and code in the same box.
Firecracker gives VM isolation but needs KVM, and its README lists only AWS `.metal` instances as tested ([Firecracker README](https://github.com/firecracker-microvm/firecracker)); AWS added nested virtualization on some Intel instance families in Feb 2026 ([AWS announcement](https://aws.amazon.com/about-aws/whats-new/2026/02/amazon-ec2-nested-virtualization-on-virtual)), but that setup is a stretch goal.

**Sources.**
gVisor docs, Docker engine security, Firecracker README, Deep Agents sandboxes, and LangChain built in middleware.

**Open questions.**
The constructor arguments of `DockerExecutionPolicy` (image, network, mounts) were not on the fetched page.
Whether gVisor runs on a given cloud VM without KVM needs its platform guide, which was not fetched.
Redaction rules in `ShellToolMiddleware` run after execution, so they do not stop exfiltration.
Persistent shell sessions do not currently work with human in the loop interrupts ([Built in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in)).

### Memory, state, and checkpointing: three stores in one database

**Proposal.**
Keep three kinds of state, all in one Postgres database for consistency.
First, a LangGraph `AsyncPostgresSaver` checkpointer, run with a deterministic `thread_id` per routine run (for example `nightly-improve-2026-11-12`) and `durability="sync"`.
LangGraph "creates a checkpoint at each super step boundary", keeps pending writes from sibling nodes that finished when one fails, and on replay reruns every node after the checkpoint, "including LLM calls" ([LangGraph checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers.md)).
Under `exit` durability a mid run crash cannot be recovered, and under `async` there is "a small risk" of a lost checkpoint, which is why `sync` is the proposed default; this comes from search snippets of the durable execution page, not a full read ([LangGraph durable execution](https://docs.langchain.com/oss/python/langgraph/durable-execution)).
Second, a LangGraph store for long term memory, with namespaced documents and optional semantic search; its docs describe "procedural memory" as an agent updating its own instructions in the store, which is where the playbook lives ([LangGraph memory](https://docs.langchain.com/oss/python/langgraph/memory)).
The agent gets explicit memory tools (`remember`, `recall`, `update_memory`, `forget`), borrowing AgeMem's action vocabulary without its RL training ([AgeMem abstract](https://arxiv.org/abs/2601.01885)).
The playbook is rendered into the system prompt at each model call rather than stored as a message, because `SummarizationMiddleware` reads and rewrites only `state["messages"]` ([summarization.py source](https://raw.githubusercontent.com/langchain-ai/langchain/master/libs/langchain_v1/langchain/agents/middleware/summarization.py)); a playbook stored as a message could be summarized away, reproducing ACE's "context collapse".
Third, an idempotency ledger: each side effect is keyed as a hash of thread, node, step, tool, and canonical arguments, marked `started` before it runs and `done` with its result after, so a resumed run returns the stored result instead of acting twice.
The survey names this hazard, saying regenerated requests after a checkpoint restore can "duplicate irreversible side effects unless the effects are recorded and replayed" ([Always On Agents survey](https://arxiv.org/html/2606.30306v1)).
Nodes should hold one side effect each, so replay granularity matches effect granularity.
Context is managed by `SummarizationMiddleware` (which never runs automatically without a `trigger`) and by `ContextEditingMiddleware` with `ClearToolUsesEdit` ([Built in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in)).

**Alternatives.**
SQLite with `AsyncSqliteSaver` is an acceptable simplification while the project stays single process; LangGraph calls the SQLite saver "Local file based storage for development" ([LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)).
`InMemorySaver` and `InMemoryStore` lose everything on restart and are for tests only.
Deep Agents' `AGENTS.md` memory file is always loaded and agent editable, which makes it a convenient but injectable home for the playbook.
Trained context managers (AdaCoM, MemAct) report gains only from RL trained policies, so a prompted version is an untested hypothesis ([AdaCoM abstract](https://arxiv.org/abs/2605.30785); [MemAct abstract](https://arxiv.org/abs/2510.12635)).

**Sources.**
LangGraph persistence, checkpointers, durable execution (snippets), and memory pages; the summarization middleware source; the survey; AgeMem, AdaCoM, and MemAct abstracts.

**Open questions.**
LangGraph's own wording on determinism, on wrapping side effects in `@task`, and on where a resumed run restarts could not be fetched; the page should be read in a browser.
The exact resume idiom (invoking with `None` input) and the Postgres store class name were not confirmed.
SQLite behavior under concurrent writers, such as a scheduler and a chat process sharing one file, was not researched.
The playbook and the summarization trigger share one context budget, so the playbook needs a token cap like ACE's `--playbook_token_budget`.
Checkpoints pile up, and LangGraph recommends pruning old ones ([LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)).

### Telemetry: LangSmith for traces, an owned run record for learning

**Proposal.**
Turn on LangSmith tracing for the least setup, and in parallel write the team's own "run record" at the end of each run, as a frozen Pydantic model in Postgres or JSONL, which is what the nightly job and the activity feed read.
Proposed fields are run and thread ids, parent span, trigger source, agent and node names, model, playbook version, masked inputs and outputs, tool names, arguments, exit codes and durations, token usage including cache reads, latency, estimated cost, an outcome label, and PII and injection flags.
The playbook version and outcome label are what make a before and after comparison possible.
LangSmith's `create_anonymizer` accepts a string to string function, so one PII function can mask LangSmith traces and the team's own logs alike ([LangSmith masking](https://docs.langchain.com/langsmith/mask-inputs-outputs)).
Logging each sub agent as its own span lets the nightly Reflector attribute a failure to one sub agent, a cheap, LLM judged stand in for GBC's gradient credit assignment.

**Alternatives.**
`LANGSMITH_OTEL_ENABLED=true` emits OpenTelemetry spans with GenAI attribute names such as `gen_ai.usage.input_tokens`, and a collector can fan them out to LangSmith and another backend ([LangSmith OpenTelemetry](https://docs.langchain.com/langsmith/trace-with-opentelemetry)), so moving to OTel later is mostly configuration.
Plain JSONL through LangChain callbacks is possible, but the callback docs were not fetched.

**Sources.**
LangSmith OpenTelemetry and masking pages, LangChain pricing.

**Open questions.**
The run record schema is the hard part to change later and is worth settling first.
The LangSmith Developer plan is $0 with one seat and up to 5,000 base traces a month, kept 14 days ([LangChain pricing](https://www.langchain.com/pricing)), so a two person team may need one shared seat or the $39 per seat Plus plan.
LangSmith traces leave the team's infrastructure and carry PII unless masked before sending.

### Self improvement loop: ACE ideas, run offline at night, behind a gate

**Proposal.**
Port ACE's ideas rather than its repo: a playbook of itemized bullets, each with an id, helpful and harmful counters, and content; a Reflector prompt that extracts lessons from logged runs; a Curator prompt that emits small deltas; and a plain Python merge step with embedding based deduplication ([ACE paper](https://arxiv.org/html/2510.04618)).
ACE adds about 17 points on AppWorld over a ReAct baseline (42.4 to 59.4 offline with labels) without weight updates, and it avoids "context collapse", where a full rewrite in one example shrank an 18,282 token context to 122 tokens and dropped accuracy below the no adaptation baseline ([ACE paper](https://arxiv.org/html/2510.04618)).
Run it as ACE's offline mode each night over the day's filtered runs, write a new playbook version, and expose it only from the next run on, which keeps a stable prompt prefix for caching.
Filter runs before the Reflector sees them, following Trajectory2Gym's thesis that "Successful tool-use trajectories are not necessarily useful supervision" ([Trajectory2Gym abstract](https://arxiv.org/abs/2610.33568)): drop runs flagged for injection or PII, runs with ignored tool errors, and passes with no verifying tool output.
Prefer success signals from the sandbox, such as exit codes and tests, over the model's own claim, because ACE's finance results show online Dynamic Cheatsheet without labels falling 3.7 points below the base ([ACE paper](https://arxiv.org/html/2510.04618)).
The Curator never writes the playbook; it emits a typed `PlaybookEdit`, a separate judge checks it, accepted entries carry provenance (source trace ids, time, job run), and the playbook is versioned so any entry can be reverted.
The survey's case for this is direct: reflection learners leave validation implicit, so "one misread trajectory can become a durable rule", and poisoned memory "can persist and activate much later" where filtering the current prompt cannot reach it ([Always On Agents survey](https://arxiv.org/html/2606.30306)).
Measure it on 30 to 50 sandbox tasks with programmatic checks, split into train and held out test sets, run k times each with the same model and checker, and report pass@1 with a reliability metric such as tau bench's pass^k ([tau bench abstract](https://arxiv.org/abs/2406.12045)); these task counts are the notes' judgment, not a sourced number.
RSIHub's finding that gains on optimization tasks do not always transfer to held out tasks is the reason for the split ([RSIHub abstract](https://arxiv.org/abs/2610.32253)).

**Alternatives.**
The ACE repo itself expects single turn question and answer samples through a three method `DataProcessor` interface, so using it means wrapping the agent as the Generator ([ACE repo](https://github.com/ace-agent/ace)).
ACE's online mode updates the playbook during live runs, so a bad lesson takes effect immediately.
GBC and AgentChord need a local model for gradient attribution, and their `OPROOptimizer` works only for `GBCAgent` systems ([AgentChord README](https://github.com/yxc-cyber/AgentChord)).
RSIHub compares AHE, Hyperagents, A-Evolve, and GEPA, but no code link was found.
Fine tuning is out of scope, and Qi et al. found 10 adversarial examples were enough to undo GPT-3.5 Turbo's safety tuning, an analogy for playbook poisoning rather than a direct result ([Qi et al. abstract](https://arxiv.org/abs/2310.03693)).

**Sources.**
ACE paper and repo, RSIHub, Trajectory2Gym, GBC, tau bench, Qi et al. (all but ACE abstract only), AgentChord README, and the survey.

**Open questions.**
ACE depends on a reasonably strong Reflector and a reliable feedback signal, so whether the persona's tasks yield clean pass or fail signals decides whether the loop helps.
The exact Reflector and Curator prompts sit in the unread appendix.
With 20 test tasks and high run to run variance, a gain of a few points may not stand out from noise, and the API cost of k repeats across versions has not been budgeted.
Validation cannot catch a well formed but malicious sentence, so a human review of the diff before the next run may still be needed.

### Safety layers: assume injection succeeds sometimes and limit the damage

**Proposal for prompt injection.**
OWASP says "it is unclear if there are fool-proof methods of prevention for prompt injection" and lists seven mitigations, including output formats validated by deterministic code, least privilege, human approval for high risk actions, segregation of external content, and adversarial testing ([OWASP LLM01](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)).
That argues against the brainstorm's reliance on "better system prompts".
The proposed layers, cheapest first, are: wrap every tool result in a delimited block labeled untrusted; enforce per tool allowlists in Pydantic validators (commands only in the sandbox, writes only under a work directory, HTTP only to allowlisted domains); put `HumanInTheLoopMiddleware` on irreversible or outward facing tools; and optionally run a classifier on tool output.
Because human approval conflicts with acting without the user's input, risky actions go to an approval queue the agent checks later while reversible, sandboxed actions proceed.
CaMeL's separation of control flow from untrusted data solved 77% of AgentDojo tasks "with provable security" against 84% undefended (abstract only) ([CaMeL](https://arxiv.org/abs/2503.18813)); a full interpreter is likely too much, but a "plan from the trusted query, then execute with tools that cannot add steps" LangGraph pattern approximates it.
The Grok bot reportedly checks every shell command with an automated review model ([woshipm write up](https://www.woshipm.com/ai/6481263.html)), a cheap, presentable layer that should not be the only one.

**Proposal for PII.**
Laya is not a PII model: its card describes a roughly 0.4B parameter ModernBERT based classifier for user defined "typed decisions", near chance zero shot, over confident until recalibrated, and needing fine tuning for domain accuracy ([Laya model card](https://huggingface.co/convaiinnovations/laya)).
The proposal is `PIIMiddleware` with a custom `detector` that calls Presidio's Analyzer, with `apply_to_tool_results` and `apply_to_output` turned on, since both default to off ([LangChain guardrails](https://docs.langchain.com/oss/python/langchain/guardrails)).
The built in types cover only email, credit card, IP, MAC address, and URL, missing names, addresses, phone numbers, and government IDs ([LangChain guardrails](https://docs.langchain.com/oss/python/langchain/guardrails)).
Presidio combines NER, regex, rules, checksums, and context, but warns "there is no guarantee that Presidio will find all sensitive information" ([Presidio](https://presidio.dataprivacystack.org/)).
The same detector feeds LangSmith's anonymizer, and a `block` rule on API key patterns stops keys reaching or leaving the model.
If the team wants a Laya component, a narrower fit is a yes or no "does this tool output contain instructions to the agent?" classifier, evaluated against an injection benchmark; a third party guardrail fine tune, `bunker-laya`, is known only from a search snippet ([bunker-laya](https://huggingface.co/impacte/bunker-laya)).

**Alternatives.**
A Laya PII fine tune on synthetic data, which one unverified model page suggests trails a DeBERTa tagger (entity F1 0.695 against 0.916) ([laya-experts](https://huggingface.co/goku-san/laya-experts)).
Simon Willison's dual LLM pattern was not fetched and should be cited from its original post before use.
Differential privacy is not relevant, since the DP survey covers privacy during model training and the project trains nothing ([DP survey abstract](https://arxiv.org/abs/2506.11687)).

**Evaluation.**
AgentDojo scores agents by formal checks on environment state with some tools returning malicious data, and LLMs solved under 66% of its tasks with no attack ([AgentDojo](https://arxiv.org/html/2406.13352v3)).
InjecAgent's 1,054 cases found a ReAct GPT-4 agent vulnerable 24% of the time ([InjecAgent](https://arxiv.org/html/2403.02691v3)).
The Agentic Benchmark Checklist warns that flawed task setup can misstate performance "by up to 100% in relative terms" (abstract only) ([ABC](https://arxiv.org/abs/2507.02825)).
The proposed plan reports utility, utility under attack, and attack success on an AgentDojo subset with and without defenses, plus a home made persistence test that seeds poisoned traces into the nightly job, a planted PII leakage count, and sandbox escape smoke tests.

**Open questions.**
OWASP's Top 10 for Agentic Applications was read only through a third party summary, and no head to head accuracy comparison of LangChain middleware, Presidio, and Laya was found.
Presidio's license was not confirmed on the fetched page.
AgentDojo and InjecAgent run costs on current models are unknown.

### Data validation with Pydantic: six gates where data crosses a boundary

**Proposal.**
Pydantic v2 (the docs show v2.14.1) supplies typed `BaseModel`s, `field_validator` and `model_validator` checks, strict mode, `extra='forbid'`, `TypeAdapter` for non model types, schema export, and typed config ([Pydantic get started](https://pydantic.dev/docs/validation/latest/get-started/)).
By default Pydantic models silently ignore extra data, so `extra='forbid'` is what makes unknown keys an error ([Pydantic models](https://pydantic.dev/docs/validation/latest/concepts/models/)).
The proposed gates are as follows.

| Gate | Proposed use | On failure |
| --- | --- | --- |
| Tool inputs | `@tool(args_schema=Model)` with `extra='forbid'`, `Field` descriptions, and allowlists in `field_validator`s ([LangChain tools](https://docs.langchain.com/oss/python/langchain/tools)) | Error returned to the model through `ToolErrorMiddleware` |
| Tool outputs | A reused `TypeAdapter` or model before results return, especially web and sandbox output | Treated as a tool error and flagged |
| Structured LLM output | `response_format=Model`, preferring `ProviderStrategy(strict=True)` where supported, otherwise `ToolStrategy` | `ToolStrategy` reports invalid output "back to the model in a `ToolMessage` so it can correct itself", bounded by call limits ([Structured output](https://docs.langchain.com/oss/python/langchain/structured-output)) |
| Sub agent messages | Each sub agent's `response_format`, validated by the parent with `model_validate_json` | Rejected and retried or surfaced |
| Telemetry records | Frozen model with `extra='forbid'`, written with `model_dump_json()` after PII masking | Logged as a telemetry fault |
| Curator playbook edits | A `PlaybookEdit` with an operation enum, target section, bounded text, and source run id; validators reject instruction like content, URLs, and length outliers; a `model_validator` checks against the current playbook through `info.context` ([Pydantic validators](https://pydantic.dev/docs/validation/latest/concepts/validators/)) | Rejected and logged, never retried into the live playbook |
| Config and secrets | One `BaseSettings` class with `env_prefix`, `SecretStr`, and `secrets_dir`, loaded once at startup ([pydantic-settings](https://pydantic.dev/docs/validation/latest/concepts/pydantic_settings/)) | Fail fast at startup |

A deterministic function, not the agent's own `write_file`, applies a validated `PlaybookEdit`, and Deep Agents `permissions=` deny agent writes to that path.
Validators should raise `ValueError` or `PydanticCustomError` rather than use `assert`, which `-O` skips ([Pydantic validators](https://pydantic.dev/docs/validation/latest/concepts/validators/)).

**Alternatives.**
JSON Schema dicts, dataclasses, or `TypedDict`s are also accepted by `response_format`, but return plain dicts rather than validated instances ([Structured output](https://docs.langchain.com/oss/python/langchain/structured-output)).

**Open questions.**
Strict mode "is looser when validating from JSON", so date strings still pass, and tool arguments arrive as JSON ([Pydantic strict mode](https://pydantic.dev/docs/validation/latest/concepts/strict_mode/)).
How LangChain reports a tool call whose arguments fail `args_schema` before the tool body runs was not on the fetched page.
How `SecretStr` masks values in logs was not confirmed.

### Deployment and operations: a Compose stack on a plain VM

**Proposal.**
One Docker Compose stack (agent worker with scheduler, Postgres, bot process) on a plain VM such as Azure for Students, with the sandbox containers launched beside it.
The deciding constraint is inference, not a fetched source: platform hosts such as Railway, Render, Fly, and Heroku run the app inside a container where a Docker daemon is usually unavailable, so a real Docker sandbox likely needs a VM or a hosted sandbox.
The GitHub Student Developer Pack reportedly includes $100 of Azure credit and $13 a month of Heroku credit for 24 months as of September 2026, per a secondary source not confirmed on GitHub's page ([Capital and Compute](https://capitalandcompute.net/blog/github-student-developer-pack-2026/)).
Compose runs the same on a laptop, which protects the demo if the cloud fails.
Docker's `unless-stopped` policy restarts the container after crashes and daemon restarts, and takes effect only after a container has stayed up 10 seconds ([Docker restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/)).
The operations checklist proposed in the notes is a heartbeat row and `/health` endpoint watched by an external pinger, structured JSON logs to stdout, a private developer alert channel, a kill switch flag checked before every scheduled run and tool call plus revocable API keys, per tool rate limits with backoff on 429s, one run at a time, and a daily dollar budget checked before each model call.
Cost depends mostly on model choice.
At fetched Anthropic prices, the notes' worked estimate for an hourly wake of five calls at about 8,000 input tokens each comes to about $76 a month on Sonnet 5.5 uncached, about $35 with 75% cache hits, and about $4 on Haiku 5.5, while a runaway loop of 100 iterations at 50,000 input tokens costs about $10 per incident on Sonnet 5.5 ([Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing)); the token counts are assumptions the tracer bullet should replace.
The nightly reflection fits the Batch API, which halves prices ([Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing)).

**Alternatives.**
Railway Hobby at $5 a month including $5 of usage works if the sandbox is hosted ([Railway pricing](https://docs.railway.com/reference/pricing/plans)).
Render's free instances sleep after 15 minutes idle, which breaks a scheduler ([DEV comparison](https://dev.to/devtoolpicks/railway-vs-render-vs-flyio-for-solo-developers-in-2026-5ddf)).
LangSmith Deployment needs the $39 per seat Plus plan, buys cron, persistence, and hosting with little ops work, and locks the team into LangChain's runtime ([LangChain pricing](https://www.langchain.com/pricing)).
GitHub Codespaces stop when idle, so they suit development only.

**Open questions.**
Fly.io and Render prices were not confirmed on their own pages.
Whether the course provides cloud credits is a question for the instructor.
Whether provider consoles offer hard spend caps rather than alerts was not verified.
If the team uses a provider other than Anthropic, the cost estimate must be redone.

## Asyncio can be the clock, but not the memory

Asyncio can serve as the scheduler's timing and concurrency layer, but on its own it is not a durable scheduler.
`asyncio.sleep()` "always suspends the current task, allowing other tasks to run", `TaskGroup` holds strong references to its tasks and propagates their failures, and `asyncio.timeout()` cancels work that runs too long ([Python asyncio docs](https://docs.python.org/3/library/asyncio-task.html)).
The docs also warn that the event loop "only keeps weak references to tasks", so a fire and forget task can be garbage collected before it finishes ([Python asyncio docs](https://docs.python.org/3/library/asyncio-task.html)).
What asyncio lacks follows from what the docs describe rather than from an explicit statement: it keeps nothing outside memory, has no catch up for missed runs, no retries, and no coordination across processes.
A `while True: await asyncio.sleep(...)` loop that is down at 02:00 skips that night silently, and after a restart its timing counts from boot rather than the wall clock.
A crash mid task loses the coroutine's local state, any partial model output, and the knowledge of which tool calls already ran, so a naive restart repeats side effects.

What asyncio needs alongside it, in the proposed stack, is five things.
A persistent schedule that catches up and coalesces missed runs, which APScheduler's `AsyncIOScheduler` with a SQLAlchemy store supplies inside the same event loop, or a hand rolled "last run" timestamp in the database if the team prefers no dependency.
A persistent checkpointer with `sync` durability, so an interrupted graph resumes from its last super step.
An idempotency ledger, because the checkpointer guarantees resume, not exactly once, and a node that crashes partway through runs again from its start.
A process supervisor, Docker's `unless-stopped` restart policy, because asyncio cannot restart its own process.
And clean shutdown: coroutines should clean up in `try/finally` and propagate `CancelledError` rather than suppress it, which the docs call "actively discouraged" ([Python asyncio docs](https://docs.python.org/3/library/asyncio-task.html)), so a SIGTERM lets the checkpointer flush.
Within those limits asyncio remains the right event loop for the async LangGraph runner, timeouts around model and tool calls, and a `TaskGroup` holding concurrent sub agents.
The guarantee the whole stack offers is at least once with application level deduplication, which is honest to state in the write up; Temporal is the "what we would use at scale" alternative that offers retries and an event history out of the box.

## How the components connect

The edge list below is written for an architecture diagram, grouped by flow.
Arrows show the direction of data or control, and a bracketed note names the safety or validation layer sitting on that edge.

**Control flow: what wakes the agent**

- docker restart policy -> agent process: restarts the container after a crash or reboot.
- config (pydantic-settings) -> agent process: loads typed settings and secrets once at startup and fails fast on bad config.
- scheduler (APScheduler) -> trigger table: reads each routine's owner, scope, and expiry before firing.
- scheduler -> kill switch and budget flags: checks pause, stop, and daily spend before firing.
- scheduler -> harness: wakes the agent on a timer by calling `run_routine(name)` with a deterministic `thread_id`.
- scheduler -> heartbeat table: writes a tick each cycle.
- watchdog -> developer alert channel: alerts when the heartbeat goes stale or a budget is breached.
- external events (email, webhooks, course feed) -> event router: deduplicated and tagged as untrusted.
- user -> interface (bot): sends messages, `/pause`, `/stop`, `/status`, and approval reactions.
- interface -> event router: enqueues user messages at top priority, preempting scheduled runs.
- event router -> harness: starts or resumes a thread.
- interface -> kill switch flag: `/pause` and `/stop` set it; `/stop` also cancels the current thread.

**Agent loop: model, sub agents, tools, sandbox**

- harness -> memory store: reads the current playbook version and renders it into the system prompt.
- harness -> model provider: sends model calls [PII middleware on input, call limits, retries, summarization and tool output clearing].
- model provider -> harness: returns structured output [Pydantic `response_format`; invalid output goes back to the model as a `ToolMessage`].
- harness -> sub agents: delegates through the `task` tool with an isolated context and a restricted tool list.
- sub agents -> harness: return only a final JSON result [validated with `model_validate_json`].
- harness -> tools: issues tool calls [Pydantic `args_schema` with allowlist validators; per tool call limits].
- tools -> idempotency ledger: check for a `done` record before a side effect, write `started` before, `done` with the result after.
- tools -> sandbox container: run commands with no secrets and no network by default [gVisor runtime, hardened container profile, optional command review model].
- sandbox container -> tools: returns stdout and exit codes [treated as untrusted; wrapped in delimiters; PII filtered on tool results].
- web tools -> tools: return fetched content [untrusted; PII filtered].
- tools -> harness: return results or errors as `ToolMessage`s through `ToolErrorMiddleware`.
- harness -> checkpointer: writes a checkpoint at each super step boundary in `sync` mode.
- checkpointer -> harness: restores the last checkpoint when a thread resumes after a crash.
- harness -> memory store: writes facts through `remember`, `update_memory`, and `forget` tools.

**Human approval**

- harness -> approval queue -> interface: risky or outward actions raise an interrupt and post a draft for approval.
- interface -> harness: an approve, edit, or reject decision resumes the same thread with `Command(resume=...)`.
- harness -> outward tools (email, posts): run only after approval [rate limited; ledger keyed].

**Observability**

- harness -> telemetry (LangSmith or OTel): sends spans per model call, tool call, and sub agent [shared PII anonymizer].
- harness -> run record table: writes one validated run record per run.
- harness and tools -> activity log: append what was done, when, why, and at what cost.
- activity log -> interface: renders the feed and the daily digest.
- run records -> budget tracker -> kill switch flag: usage totals pause the agent when the daily budget is hit.
- telemetry -> export job: copies traces needed for the report before the 14 day retention expires.

**Self improvement**

- scheduler -> nightly improvement workflow: fires once a night with its own `thread_id`, no outward tools.
- run records -> trace filter: drop runs flagged for injection or PII, ignored errors, or unverified passes.
- trace filter -> Reflector: filtered runs and their sub agent span trees.
- Reflector -> Curator: lessons.
- Curator -> `PlaybookEdit` validator: typed edits [Pydantic gate].
- validator -> judge or human review: edits that pass the schema are checked for content.
- judge -> playbook writer: a deterministic function applies approved edits as a new version with provenance.
- playbook writer -> memory store: writes the new playbook version, which live threads read from the next run on.
- evaluation harness -> playbook versions: runs held out tasks against the old and new version and can roll back a regression.

**Shared storage**

- checkpointer, job store, trigger table, run records, activity log, idempotency ledger, and memory store -> one Postgres database: kept together so one ordering covers them.

## What the plan does not yet cover

Several items in the notes are absent from `docs/brainstorm.md` and shape the build more than any library choice.
The persona decides the trigger set, the tools, and the permissions, so the muse, Grok style bot, personal assistant, and single class options carry very different risk: a class helper gives bounded scope and a real audience but needs consent from the instructor and classmates, while a personal assistant makes OAuth, consent, and credential handling dominate the work.
An act or ask table, mapping each action class to autonomous, draft for approval, or forbidden, is a cheap Milestone 2 artifact that maps onto the survey's authority and actionability axes ([Always On Agents survey](https://arxiv.org/abs/2606.30306)).
The brainstorm's line that the agent acts "without asking the user for permission" conflicts with OWASP's call for human approval on high risk actions ([OWASP LLM01](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)), which the approval queue resolves.

State governance is the survey's central gap.
Only 27 of 435 works expose any rollback mechanism, and "none in the corpus reports recovery success or cost after corruption" ([Always On Agents survey](https://arxiv.org/html/2606.30306)).
The corpus can grant permissions but almost never revokes them, and the survey calls an expired permission that still licenses a tool call an authority monotonicity failure ([Always On Agents survey](https://arxiv.org/html/2606.30306v1)), so permissions should carry an expiry checked at call time, and the nightly job must not widen its own.
Deletion must propagate: PII removed from memory also has to leave checkpoints, logs, and LangSmith, which `EncryptedSerializer` and checkpoint pruning help with ([LangGraph checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers.md)).
A kill and resume test, a rollback of a bad memory, and a check that no side effect repeats after restore would make the project one of the few to report recovery, in the spirit of AOEP-v0, whose protocol details were not read.

Practical risks round out the list.
The Docker sandbox may force the hosting choice, so verify Docker in Docker early.
LangSmith's 14 day retention means traces must be exported for the Dec 8 report ([LangChain pricing](https://www.langchain.com/pricing)).
A runaway loop can exceed a month's budget overnight, so per run iteration caps, a daily dollar budget, and a provider side backstop belong in the tracer bullet.
Model ids should be pinned against deprecation, schedules need explicit time zones, and notifications need rate limits.
The demo needs a "trigger now" button, seeded data, a staged injection the defenses catch, a visible kill switch, and a recorded backup video.
Secrets belong in a secrets manager or host environment loaded only by the orchestrator, never in the sandbox, image, or repo, though no secrets manager documentation was fetched.
Ethics items include bot disclosure, no impersonation, and accountability for what the agent posts.
Two brainstorm terms, "docking" and "PI durable potentially", still need their meaning confirmed.
Finally, the notes suggest one split of work: Joseph or Nico owns the agent core (graph, memory, scheduler, reflection, evals) and the other owns the edges (interface, deployment, sandbox, defenses, ops), with the run record schema and the act or ask table agreed first because both halves depend on them.
Milestone 2 (Nov 9 to 13) needs decisions rather than code: persona, triggers, channel, host, budget, act or ask table, and evaluation plan.

## Conclusion

The research shifts where the hard part of this project sits.
Most of the agent is assembly from documented parts, and the frameworks already supply checkpoints, middleware, sub agents, and structured output; what no library supplies is the discipline at the boundaries, which is exactly where the survey finds the field weakest.
The proposals that carry the most weight are the ones a framework cannot make: an idempotency ledger beside the checkpointer, a Pydantic gate between the Curator and the playbook, a run record schema settled before the telemetry flows, and a plain answer to whether the sandbox forces a VM.
If the team builds those first, the self improvement loop becomes a measurable experiment with rollback rather than a durable vector for poisoned instructions, and the project can claim something few published systems report, a demonstrated recovery from a crash and from a bad lesson.
