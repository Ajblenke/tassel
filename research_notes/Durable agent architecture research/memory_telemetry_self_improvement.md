# Memory, context management, telemetry, and the self improvement loop

Source coverage, so the report writer can weigh each claim:

- **Read in depth (HTML full text or full page):** the ACE paper HTML (arxiv.org/html/2510.04618, about the first 100,000 of 131,009 characters; the appendix tail was not read), the ACE GitHub README, the AgentChord GitHub README, the LangChain built in middleware docs, the `summarization.py` source on the LangChain master branch, the LangGraph memory concepts page, the LangSmith OpenTelemetry page, and the LangSmith masking page.
- **Abstract only:** RSIHub (2610.32253), Trajectory2Gym (2610.33568), GBC (2606.28187), AdaCoM (2605.30785), MemAct (2510.12635), AgeMem (2601.01885), and τ-bench (2406.12045).
- **Not fetched:** https://ace-agent.github.io/ (the paper and repo covered the same ground), LangSmith pricing, LangChain callback handler docs, and the LangGraph Postgres store docs.
- **How pages were read:** every page went through a fetch tool that summarizes with a small model. Exact numbers below are as the tool quoted them. Spot check them against the PDF before they go into a graded report.

## ACE: roles, delta updates, grow and refine, context collapse, modes, results, repo needs, cost

### Takeaway
ACE improves an agent without training. It keeps a "playbook" of itemized bullets and updates it with small deltas, using three LLM roles (Generator, Reflector, Curator), and the merge step is deterministic code rather than an LLM rewrite. On AppWorld it adds about 17 points over a ReAct baseline with no weight updates. It needs a reliable feedback signal, either labels or execution success, and it can degrade without one. That makes it the strongest candidate for this project, as long as the agent's tasks give a clear pass or fail signal.

### Cited Findings
- **Roles.**
  - The Generator produces reasoning trajectories for new queries.
  - The Reflector critiques those traces to extract lessons, optionally over multiple refinement rounds.
  - The Curator synthesizes the lessons into compact "delta entries", which "non-LLM logic" merges into the context. — [ACE paper](https://arxiv.org/html/2510.04618)
- **Delta updates.** The context is a set of itemized bullets, not one monolithic prompt. Each bullet has metadata (a unique ID, plus counters for how often it was marked helpful or harmful) and content (a strategy, domain concept, or failure mode). The paper names three benefits: localization, fine grained retrieval, and incremental adaptation. — [ACE paper](https://arxiv.org/html/2510.04618)
- **Grow and refine.**
  - Bullets with new IDs are appended, and existing bullets are updated in place (for example, a counter is incremented).
  - Deduplication compares bullets by semantic embeddings.
  - Refinement runs either proactively after each delta or lazily when the context window is exceeded. — [ACE paper](https://arxiv.org/html/2510.04618)
- **Context collapse** is what happens when an LLM fully rewrites the accumulated context at each step and compresses it into a much shorter, less informative summary. In the paper's AppWorld example with Dynamic Cheatsheet, the context held 18,282 tokens at 66.7 accuracy at step 60. One step later it had collapsed to 122 tokens at 57.1 accuracy, below the no adaptation baseline of 63.7. — [ACE paper](https://arxiv.org/html/2510.04618)
- **Brevity bias** is the tendency of prompt optimization to drift toward short, generic instructions that lose domain detail. — [ACE paper](https://arxiv.org/html/2510.04618)
- **Modes.**
  - Offline: the playbook is optimized on a train split, then evaluated on a test split (pass@1).
  - Online: samples are processed one at a time on the test split. The model predicts with the current playbook, then the playbook is updated from that sample. — [ACE paper](https://arxiv.org/html/2510.04618)
- **Labels are not strictly required.** ACE can learn from execution feedback, such as code success or failure on AppWorld. Without reliable signals, though, performance can degrade. — [ACE paper](https://arxiv.org/html/2510.04618)
- **Experimental setup.** The default backbone for all three roles is DeepSeek-V3.1 in non thinking mode. The appendix also tests GPT-OSS-120B, GPT-5.1, and Llama-3.3-70B-Instruct. Batch size is 1, and both Reflector rounds and offline epochs are capped at 5. — [ACE paper](https://arxiv.org/html/2510.04618)
- **AppWorld results** (average of TGC and SGC):
  - Base ReAct: 42.4.
  - Offline with labels: ICL 46.0, GEPA 46.4, ACE 59.4 (+17.0).
  - Offline without labels: ACE 57.2 (+14.8).
  - Online without labels: Dynamic Cheatsheet 51.9, ACE 59.5 (+17.1).
  - ReAct plus ACE (59.4) is close to IBM CUGA (60.3) on the leaderboard. The paper calls this a rough reference, not a methodological baseline. — [ACE paper](https://arxiv.org/html/2510.04618)
- **Finance results** (FiNER and Formula average):
  - Base: 69.1.
  - Offline ACE with labels: 81.9 (+12.8). Without labels: 77.1 (+8.0).
  - Online ACE with labels: 76.6 (+7.5). Without labels: 72.9 (+3.8).
  - Online Dynamic Cheatsheet without labels fell below the base, to 65.4 (−3.7). This is direct evidence that a weak feedback signal can hurt. — [ACE paper](https://arxiv.org/html/2510.04618)
- **Ablations (AppWorld):**
  - Without the Reflector and without multiple epochs: 55.1.
  - Without multiple epochs: 56.8.
  - Full: 59.4.
  - Online without an offline warmup: 56.1. With warmup: 59.5. — [ACE paper](https://arxiv.org/html/2510.04618)
- **Cost.**
  - AppWorld offline, compared with GEPA: latency fell from 53,898 s to 9,517 s (−82.3%), and rollouts from 1,434 to 357 (−75.1%).
  - FiNER online, compared with Dynamic Cheatsheet: latency fell from 65,104 s to 5,503 s (−91.5%), and token cost from $17.7 to $2.9 (−83.6%).
  - With GPT-5.1 prompt caching, 91.8% of input tokens were served from cache, which cut billed input cost by 82.6%. — [ACE paper](https://arxiv.org/html/2510.04618)
- **Stated limitations.**
  - ACE depends on a reasonably strong Reflector. A weak one makes the context noisy or harmful.
  - Without reliable feedback, spurious signals can pollute the context.
  - Some tasks, such as HotPotQA and Game of 24, don't need rich contexts. — [ACE paper](https://arxiv.org/html/2510.04618)
- **Repo setup.** The repo uses Python with `uv` (`uv sync`) and a `.env` file holding API keys. `api_provider` accepts `sambanova` (the default), `together`, `openai`, or `commonstack`. The default model for each role is `DeepSeek-V3.1`, and the license is Apache-2.0. — [ACE repo](https://github.com/ace-agent/ace)
- **DataProcessor interface.** A new task implements three methods, described as "Only 3 methods needed":
  - `process_task_data(raw_data)` returns a list of dicts with keys `context`, `question`, `target`, and `others`.
  - `answer_is_correct(predicted, ground_truth)` decides whether one prediction is right.
  - `evaluate_accuracy(predictions, ground_truths)` scores a set of predictions.
  The extension guide is `EXTENDING_ACE.md`. — [ACE repo](https://github.com/ace-agent/ace)
- **Run modes and flags.** The modes are `offline`, `online`, and `eval_only`. Flags include:
  - `--playbook_token_budget` (default 80000)
  - `--max_num_rounds` (3)
  - `--curator_frequency` (1)
  - `--online_eval_frequency` (15)
  - `--no_ground_truth`
  - `--use_bulletpoint_analyzer` with `--bulletpoint_analyzer_threshold` (0.9) for deduplication
  - `--generator_model`, `--reflector_model`, and `--curator_model`, one per role
  - `--test_workers` (20)
  The README gives no direct cost guidance. — [ACE repo](https://github.com/ace-agent/ace)

### Inferences
- **The repo's shape is single turn.** The DataProcessor interface expects question and answer samples (`context`, `question`, `target`), not multi step agent runs inside our LangGraph agent. Using the repo as is would mean wrapping our agent behind the Generator role, or porting only the ideas. Porting the ideas looks smaller and keeps us out of a second framework:
  - a playbook stored as a list of bullet objects with an id, helpful and harmful counters, and content
  - a Reflector prompt
  - a Curator prompt that emits JSON deltas
  - a plain Python merge step
  - embedding based deduplication
  Before choosing, check `EXTENDING_ACE.md` to see whether agent style tasks are supported.
- **A nightly job maps onto offline mode.** The job would replay the day's logged runs, plus a fixed training set, through Reflector and Curator, then write a new playbook version. Online mode, where the playbook updates during live runs, adds risk: a bad lesson takes effect immediately. That is a choice that is hard to reverse at runtime, so offline nightly with a versioned playbook seems the safer default.
- **The feedback signal is the critical dependency.** The Docker sandbox gives a natural one, since commands and tests pass or fail. The finance no label result (Dynamic Cheatsheet −3.7) is a warning against learning from self judged success.
- **Cost.** The paper shows prompt caching cutting billed input cost sharply. A stable playbook prefix in the system prompt would benefit from provider prompt caching, and that argues for updating the playbook only at night, not mid session.

### Gaps
- I did not read the tail of the paper, about the last 31,000 characters (appendix prompts and the full cost tables). The exact Reflector and Curator prompts are there and should be read before implementation.
- I did not fetch https://ace-agent.github.io/.
- I found no absolute dollar cost for a full ACE run on AppWorld. The only absolute figure is FiNER online at $2.9 with DeepSeek-V3.1, and that does not transfer to other providers or models.

## RSIHub: methods covered, fine tuning, code usability

### Takeaway
RSIHub (submitted 23 Oct 2026) is a framework for comparing "agent evolution" methods that use execution feedback to improve prompts, skills, tools, and orchestration. Its most useful lesson for us is about evaluation, not code: method rankings vary across settings, and gains on optimization tasks don't always carry over to held out tasks. I found no code link.

### Cited Findings
- **Design.** RSIHub builds methods from reusable operators and declared mutable resources. The framework handles execution, evaluation, recovery, and lineage tracking, and keeps evaluation separate from the mutable parts so results stay linked to candidates and evaluation conditions. — [RSIHub abstract](https://arxiv.org/abs/2610.32253)
- **Methods covered:** AHE, Hyperagents, A-Evolve, and GEPA, all implemented "without modifying the framework core." — [RSIHub abstract](https://arxiv.org/abs/2610.32253)
- **Evaluation.** The methods were evaluated with MiniSWE and Codex on Terminal Bench 2 and τ³ Banking. The largest overall pass@1 gain was 13.5 percentage points. Rankings vary across settings, and optimization task gains don't always transfer to held out tasks. — [RSIHub abstract](https://arxiv.org/abs/2610.32253)
- **Code.** The paper describes RSIHub as "open-source", but the arXiv page shows no repository link. — [RSIHub abstract](https://arxiv.org/abs/2610.32253)

### Inferences
- The improvements described (prompts, skills, tools, orchestration) are artifacts outside the model, so the methods probably don't need fine tuning. The abstract does not state this, though, so treat it as unverified.
- RSIHub's design principle is worth copying even without its code. Keep the evaluator and task set fixed and separate from the thing being improved (the playbook), and log lineage: which playbook version, built from which runs, produced which scores.
- The transfer finding argues for a held out split. The nightly job should learn from one set of tasks and be judged on another.

### Gaps
- I read the abstract only. I could not determine whether any covered method needs weights, nor whether the code is public or usable with LangGraph. The next step is to search GitHub for "RSIHub" or open the PDF.

## Trajectory2Gym: filtering trajectories before learning from them

### Takeaway
A successful run is not automatically a good lesson. A run can succeed while containing actions the agent could not have justified from what it saw. Trajectory2Gym itself is a fine tuning method (Qwen3), which is out of scope, but the filtering lesson carries straight over to choosing which runs the Reflector learns from.

### Cited Findings
- The paper's thesis: "Successful tool-use trajectories are not necessarily useful supervision." — [Trajectory2Gym abstract](https://arxiv.org/abs/2610.33568)
- Supervision should come from "grounded decisions in their realized executions," with each supervised action "supported by the learner-visible interaction history." Data is then selected by structural support. — [Trajectory2Gym abstract](https://arxiv.org/abs/2610.33568)
- The method uses parent normalized fine tuning on five Qwen3 scales and evaluates on Tau1, Tau2, and BFCL. The largest gains are in stateful, multi turn interactions. — [Trajectory2Gym abstract](https://arxiv.org/abs/2610.33568)

### Inferences
- Before the nightly Reflector sees a run, apply a cheap filter. Drop or flag runs that:
  - succeeded by luck, such as a retry storm, or a pass with no verifying tool output
  - had injected content or PII flagged in the transcript
  - had tool errors that were silently ignored
  Prefer runs where the success signal came from the sandbox (exit code or test pass), not from the model's own claim.
- Successful runs aren't automatically good lessons, and failed runs aren't automatically bad ones. ACE learns from both, through its helpful and harmful counters.

### Gaps
- I read the abstract only. I don't know the concrete "structural support" scoring rule or whether it can run without training.

## GBC and AgentChord: credit assignment to the failing sub agent

### Takeaway
GBC finds which agent caused an error by computing token level, gradient based connection weights between agents, which needs model internals. The AgentChord README ties gradient computation to a local model. Separately, it exposes an `OPROOptimizer` that can be driven by an API model through LiteLLM. In short, the attribution needs open weights, while the prompt optimizer can use an API model. Whether OPRO alone is useful without the gradient attribution is unclear.

### Cited Findings
- GBC models a multi agent system as a computational graph. It uses gradient based connection weights to measure, at the token level, how each agent's output affects downstream agents. It builds an attribution graph, propagates task loss backward, and uses the result for targeted prompt optimization. It is evaluated on MultiWOZ and τ-bench. — [GBC abstract](https://arxiv.org/abs/2606.28187)
- AgentChord lists "Connection and gradient strategies if a local model is used." Its local example uses `model_path`, a 4 bit `BitsAndBytesConfig`, and a chat template. Hosted models appear only through `client_model`. — [AgentChord README](https://github.com/yxc-cyber/AgentChord)
- From the README: "For optimization, use `OPROOptimizer` with your agents and a model config for the optimizer." The example sets the optimizer to `openai/gpt-4o-mini`. The project is "Based on LiteLLM." — [AgentChord README](https://github.com/yxc-cyber/AgentChord)
- From the README: "Note that optimization only works for `GBCAgent` systems." The license is MIT. — [AgentChord README](https://github.com/yxc-cyber/AgentChord)

### Inferences
- With hosted API models only, we cannot compute GBC's gradient attribution, because we have no token gradients. The OPRO path would still run, but without the attribution signal it reduces to plain prompt optimization. It also requires rebuilding sub agents as `GBCAgent`, which adds a second agent framework next to LangGraph.
- A cheaper, borrowable version of the idea needs no weights. Log every sub agent's input and output as separate spans (see the telemetry section). Then let the nightly Reflector see the span tree, so it can attribute a failure to a sub agent and write the bullet into that sub agent's playbook. This is heuristic, LLM judged credit assignment, not GBC.

### Gaps
- I read the abstract and README only. I could not confirm from the text whether the OPRO path can use any attribution signal when every agent is an API model, or which backbone models the paper used. The PDF is needed to settle this.

## AdaCoM, MemAct, AgeMem: what can be borrowed without RL training

### Takeaway
All three papers train something with RL:
- AdaCoM trains an external context manager.
- MemAct trains the agent to edit its own context.
- AgeMem trains the agent to use memory tools.

What carries over without training is the action vocabulary and the architecture. Untrained, these become prompted tools or a separate prompted manager, and none of the papers shows that the untrained version helps.

### Cited Findings
- **AdaCoM** trains an external LLM that "manages the context of a frozen agent" through flexible modification actions and end to end RL. It preserves task constraints and progress while "pruning stale content."
  - Prior approaches that train the agent itself are called "impractical for closed-source agents."
  - The paper reports a "Fidelity-Reliability Trade-off": stronger agents benefit from higher fidelity context, and weaker agents need more aggressive compression. — [AdaCoM abstract](https://arxiv.org/abs/2605.30785)
- **MemAct** frames context management "as in-place editing operations (deletion, insertion)," trained with end to end RL using Dynamic Context Policy Optimization (DCPO). MemAct-RL-14B "matches the accuracy of models 16× larger while reducing average context length by 51%." — [MemAct abstract](https://arxiv.org/abs/2510.12635)
- **AgeMem** "exposes memory operations as tool-based actions" for long and short term memory: store, retrieve, update, summarize, discard. It is trained with three stage progressive RL and a step wise GRPO variant, and outperforms memory augmented baselines on five long horizon benchmarks. The abstract gives no scores. — [AgeMem abstract](https://arxiv.org/abs/2601.01885)

### Inferences
- **From AgeMem:** give the agent explicit memory tools backed by the LangGraph store: `remember(fact)`, `recall(query)`, `update_memory(id, fact)`, `forget(id)`. This is how LangGraph's own docs describe "hot path" memory writing (see the LangGraph section). The agent will use these tools less skillfully than an RL trained one.
- **From MemAct:** an in place delete or insert action over the working context can be approximated with LangChain's `ContextEditingMiddleware` and `ClearToolUsesEdit` (deterministic), or with a custom tool that removes message ids.
- **From AdaCoM:** keep the context manager separate from the agent. A deterministic manager, such as summarization middleware plus tool output clearing, is the no training baseline. The fidelity and reliability finding suggests setting compression thresholds per model rather than globally.
- All three abstracts report gains from trained policies only. A prompted version is an untested hypothesis, so a write up should not claim these papers' gains for it.

### Gaps
- I read all three as abstracts only. I don't have the exact action schemas or prompts, or AdaCoM's action set. The full texts are needed to copy tool definitions faithfully.

## Telemetry: LangSmith vs OpenTelemetry vs plain JSONL; fields; cost; privacy

### Takeaway
These options are not mutually exclusive. LangChain and LangGraph can emit OpenTelemetry spans through `LANGSMITH_OTEL_ENABLED`. Those spans can go to LangSmith, to any OTel backend, or to both through a collector, and they use the GenAI semantic convention field names. LangSmith also has built in input and output masking hooks that a PII model could plug into. A local JSONL record, the dataset the nightly job reads, can sit alongside either.

### Cited Findings
- **Turning on OTel export.**
  - `LANGSMITH_OTEL_ENABLED=true` (with `LANGSMITH_TRACING=true`) enables OpenTelemetry for LangChain and LangGraph apps.
  - `LANGSMITH_OTEL_ONLY="true"` sends only to the OTel endpoint (SDK ≥ 0.4.1).
  - The standard `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_EXPORTER_OTLP_HEADERS`, `OTEL_SERVICE_NAME`, and `OTEL_RESOURCE_ATTRIBUTES` apply. — [LangSmith OTel docs](https://docs.langchain.com/langsmith/trace-with-opentelemetry)
- **Exporting elsewhere.** LangChain traces can go to other backends in two ways: register a global `TracerProvider` with an `OTLPSpanExporter`, or run an OpenTelemetry Collector with two `otlphttp` exporters to fan out to LangSmith and another backend. — [LangSmith OTel docs](https://docs.langchain.com/langsmith/trace-with-opentelemetry)
- **Mapped GenAI attributes:**
  - `gen_ai.system`, `gen_ai.operation.name`
  - `gen_ai.input.messages`, `gen_ai.output.messages`
  - `gen_ai.request.model`, `gen_ai.request.temperature`, `gen_ai.request.max_tokens`
  - `gen_ai.tool.name`
  - `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.total_tokens`
  - `gen_ai.usage.cache_read.input_tokens`, `gen_ai.usage.cache_write.input_tokens`, `gen_ai.usage.reasoning.output_tokens`
  - LangSmith specific attributes: `langsmith.span.kind`, `langsmith.trace.name`, `langsmith.metadata.{key}`. — [LangSmith OTel docs](https://docs.langchain.com/langsmith/trace-with-opentelemetry)
- **Masking.**
  - `LANGSMITH_HIDE_INPUTS` and `LANGSMITH_HIDE_OUTPUTS` hide everything.
  - `Client(hide_inputs=fn, hide_outputs=fn)` transforms payloads.
  - `create_anonymizer` accepts regex patterns or a string to string function, and takes precedence over `hide_*`. It is skipped if the HIDE environment variables are true, searches 10 nesting levels by default (`max_depth`), and serializes to JSON first.
  - `process_inputs` and `process_outputs` on `@traceable` customize individual functions.
  - The docs' regex PII example is "not exhaustive." — [LangSmith masking docs](https://docs.langchain.com/langsmith/mask-inputs-outputs)

### Inferences
- **Proposed fields per run**, combining the GenAI attributes above with what the self improvement loop needs:
  - **Identity:** run id, thread id, parent span id, and a trigger field (user prompt or scheduled routine).
  - **Versions:** agent, sub agent, and node name; model; playbook version id.
  - **Payloads:** input and output messages, after PII masking.
  - **Tools:** tool name and arguments, exit code, and duration.
  - **Usage:** input, output, and cache read tokens; latency; estimated cost.
  - **Signals:** an outcome label (sandbox pass or fail, user feedback), a PII flag, and an injection flag.
  - The playbook version and outcome label are what make before and after comparison possible.
- **Privacy.** The PII model (Laya) could be the string to string function passed to `create_anonymizer`, so the same masking applies to LangSmith and to our own logs. That means a single masking function in one place, with no rule duplicated across sinks.
- **Recommendation.** Start with LangSmith tracing (least setup) plus our own JSONL or SQLite "run record" written at the end of each run as the nightly job's input. Switching to OTel only later is mostly configuration. This choice is easy to reverse, while the run record schema is the thing that's hard to change later. That is the decision worth settling first.

### Gaps
- I did not fetch LangSmith pricing or free tier limits, data retention, or self hosting terms, so I can't state costs.
- I did not fetch LangChain `BaseCallbackHandler` docs, so the "plain JSONL callbacks" option is unsourced here and only my inference.
- I found no source comparing OTel and LangSmith overhead.

## LangGraph long term memory store; playbook in the system prompt versus summarization middleware

### Takeaway
LangGraph's store holds namespaced JSON documents with optional semantic search. Its docs explicitly describe "procedural memory" as an agent updating its own instructions in the store, which is exactly where an ACE playbook would live. `SummarizationMiddleware` only touches `state["messages"]`. A playbook injected as the system prompt at model call time is therefore never summarized away. A playbook stored as a message in state could be summarized, and that would reproduce ACE's "context collapse."

### Cited Findings
- **Store interface.** Long term memory is shared across threads and lives in "custom 'namespaces'". The API is `store.put(namespace, key, value)`, `store.get(namespace, key)`, and `store.search(namespace, filter=..., query=...)`. — [LangGraph memory docs](https://docs.langchain.com/oss/python/langgraph/memory)
- **Memory types.**
  - Semantic memory (facts) is kept as a profile or a collection.
  - Episodic memory (experiences) is often stored as few shot examples.
  - Procedural memory (instructions) is "more common for agents to modify their own prompts". The docs' example has an `update_instructions` node write instructions to the store, and a `call_model` node read them back. — [LangGraph memory docs](https://docs.langchain.com/oss/python/langgraph/memory)
- **When memories are written.** Hot path writes give real time updates at a latency cost. Background writes "eliminate latency in the primary application," but other threads may see stale context. — [LangGraph memory docs](https://docs.langchain.com/oss/python/langgraph/memory)
- **Store backends.** From the docs: "InMemoryStore saves data to an in-memory dictionary. Use a DB-backed store in production use." Semantic search is configured as `InMemoryStore(index={"embed": embed, "dims": ...})`. — [LangGraph memory docs](https://docs.langchain.com/oss/python/langgraph/memory)
- **SummarizationMiddleware parameters.**
  - `model` and `trigger` (fraction, tokens, or messages, combined with AND or OR). With no `trigger`, it never runs automatically.
  - `keep` (default `('messages', 20)`).
  - `token_counter` (character based by default).
  - `summary_prompt`.
  - `trim_tokens_to_summarize` (default 4000). — [LangChain middleware docs](https://docs.langchain.com/oss/python/langchain/middleware/built-in)
- **SummarizationMiddleware behavior**, from the source:
  - It runs in `before_model` and reads only `state["messages"]`.
  - It replaces history with `RemoveMessage(id=REMOVE_ALL_MESSAGES)`, then a `HumanMessage` "Here is a summary of the conversation to date: ..." tagged `lc_source: "summarization"`, then the preserved messages.
  - `_find_safe_cutoff_point` moves the cutoff back to the `AIMessage` whose `tool_calls` match, so tool call and result pairs aren't split. — [summarization.py source](https://raw.githubusercontent.com/langchain-ai/langchain/master/libs/langchain_v1/langchain/agents/middleware/summarization.py)
- **Tool output clearing.** `ContextEditingMiddleware` with `ClearToolUsesEdit` takes `trigger` (default 100000 tokens), `keep` (3 recent tool results), `clear_at_least`, `clear_tool_inputs`, `exclude_tools`, and `placeholder` (`[cleared]`). — [LangChain middleware docs](https://docs.langchain.com/oss/python/langchain/middleware/built-in)

### Inferences
- **Proposed layout:**
  - The playbook lives in the store under a namespace such as `("playbook", agent_name)`, as versioned bullet documents.
  - A small middleware or node reads the current version and renders it into the system prompt for each model call.
  - Summarization and tool clearing manage only the message history.
  - This separation keeps the playbook immune to summarization, and it gives a stable prefix that prompt caching can reuse. Caching benefit is the ACE paper's cost result, but I haven't verified it for our provider.
- **Coupling to watch.** The playbook's token size and the summarization `trigger` share one context budget. A growing playbook leaves less room before summarization fires, so the playbook needs a token cap like ACE's `--playbook_token_budget`.
- **Summaries are lossy.** A mid run summary could still drop a lesson the agent had just applied. The summary itself is not where durable lessons should go. Durable lessons go through the nightly Curator into the store.
- **Writes happen in the background.** A nightly self improvement job is LangGraph's "background" memory writing, and live threads see the new playbook only from the next run on. That is acceptable and simpler to reason about.

### Gaps
- I did not confirm the exact class name and config of the Postgres backed store (`PostgresStore`) from docs fetched in this session. The persistence guide should be checked.
- I did not verify whether the `create_agent` system prompt can be swapped dynamically per call through a documented middleware hook. The middleware docs page should be checked for dynamic prompt middleware.

## How to measure whether the loop helped

### Takeaway
Run a fixed task set, split into a train set the loop learns from and a held out test set, under two conditions: a baseline playbook (empty or v0) and the improved playbook. Repeat each task several times, because agents are inconsistent. Report pass@1 alongside a reliability metric such as pass^k, and keep the evaluator and model fixed. ACE, RSIHub, and τ-bench each supply one piece of this.

### Cited Findings
- ACE reports pass@1 on held out test splits, comparing a no adaptation baseline with the adapted playbook. Its ablations isolate each component (Reflector, multiple epochs, warmup). — [ACE paper](https://arxiv.org/html/2510.04618)
- ACE's context collapse example shows an adapted context dropping below the no adaptation baseline (57.1 against 63.7). The baseline comparison must be checked over time, not only at the end. — [ACE paper](https://arxiv.org/html/2510.04618)
- RSIHub keeps evaluation separate from mutable resources, ties results to candidate and evaluation conditions, and finds that optimization task gains don't always transfer to held out tasks, with rankings varying across settings. — [RSIHub abstract](https://arxiv.org/abs/2610.32253)
- τ-bench proposes pass^k "to evaluate the reliability of agent behavior over multiple trials." gpt-4o succeeds on fewer than 50% of tasks, and pass^8 is below 25% in retail. — [τ-bench abstract](https://arxiv.org/abs/2406.12045)

### Inferences
- **Smallest credible protocol for two students in about 6 weeks:**
  1. Write about 30 to 50 sandbox tasks with programmatic pass or fail checks, split roughly 60/40 into train and test.
  2. Run the test set k times (k = 3 to 5) with playbook v0. Record pass@1 and pass^k per task.
  3. Run the nightly loop on train set runs for N nights or epochs.
  4. Rerun the test set k times with the new playbook, with the same model, temperature, and checker.
  5. Report the mean difference with a paired bootstrap or sign test over tasks, and plot the score after each playbook version to catch collapse.
  6. Log the playbook token count per version.
- **Feasibility.** The loop itself (Reflector and Curator prompts, a merge function, a versioned store) is a few hundred lines and fits the timeline. The expensive and risky parts are writing tasks with reliable automatic checkers and paying for k repeats. The biggest risk is the noise floor: with 20 test tasks and high run to run variance, a real gain of a few points may not be distinguishable from noise. Budget the API cost of k × tasks × versions before committing to the numbers above.
- **Seeing the effect quickly.** The baseline condition is cheap to reproduce, because "playbook off" is just an empty store namespace. A demo can show the same task with the playbook on and off.

### Gaps
- I found no source giving a recommended number of repeats or tasks for detecting a given effect size in agent evaluations. The numbers above are my judgment, not sourced.
- I did not find a published per task cost for our planned model, so the evaluation budget is unknown.
