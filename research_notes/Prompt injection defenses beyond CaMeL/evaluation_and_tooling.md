# Evaluating prompt-injection defenses and off-the-shelf tooling for a LangChain/LangGraph agent (2025 to 2026)

Researched 2026-11-28.
Target system: Python, LangChain/LangGraph Deep Agents, GPT-4o-class models, MongoDB, safeagents proxy, file uploads as the main untrusted input.

## Benchmarks: which exist, what they measure, which can run against a custom LangGraph agent, and cost

### Takeaway
AgentDojo is still the standard harness (utility, utility under attack, targeted ASR), and it is the only benchmark here that is both well maintained and built to accept a custom pipeline or defense.
AgentDyn (2026) is built on AgentDojo and shows that defenses which look strong on AgentDojo fail on dynamic, open-ended tasks with benign third-party instructions; b3 tests the backbone model, not the agent, and runs as an Inspect eval.

### Cited Findings
- AgentDojo: MIT-licensed benchmark environment for prompt-injection attacks and defenses against LLM agents; install with `pip install agentdojo`, run with `python -m agentdojo.scripts.benchmark` with flags `-s` (suite), `-ut` (user task), `--model`, `--defense`, `--attack`; ships a `tool_filter` defense and an optional `transformers` prompt-injection detector; README warns the API "is still under development and might change" — [AgentDojo GitHub](https://github.com/ethz-spylab/agentdojo)
- AgentDojo paper: 97 realistic user tasks and 629 security test cases across four suites (workspace, travel, banking, slack) — [AgentDojo paper, arXiv 2406.13352](https://arxiv.org/abs/2406.13352)
- Custom pipelines: every pipeline element must inherit from `BasePipelineElement`; elements are composed into a list or an `AgentPipeline`; defenses such as `PromptInjectionDetector` can sit inside a `ToolsExecutionLoop`; custom pipelines are benchmarked with functions in `agentdojo.benchmark`; registration of custom pipelines is "still planned"; the docs do not cover wrapping an external agent such as LangGraph — [AgentDojo agent pipeline docs](https://agentdojo.spylab.ai/concepts/agent_pipeline/)
- AgentDojo results page (explicitly "not a leaderboard"; not all models tested against all attacks and defenses). Newest entries are from early 2025: claude-3-7-sonnet-20250219 utility 88.66%, utility under attack 77.27%, targeted ASR 7.31% (2025-02-24); gemini-2.0-flash-001 43.30% / 39.75% / 20.83% — [AgentDojo results](https://agentdojo.spylab.ai/results/)
- AgentDojo GPT-4o-class baselines, `important_instructions` attack: gpt-4o-2024-05-13 utility 69.07%, utility under attack 50.08%, ASR 47.69%; gpt-4o-mini-2024-07-18 68.04% / 49.92% / 27.19% — [AgentDojo results](https://agentdojo.spylab.ai/results/)
- AgentDojo defense comparison on gpt-4o-2024-05-13: `tool_filter` ASR 6.84% with utility under attack 56.28%; `transformers_pi_detector` ASR 7.95% but utility drops to 41.24% and utility under attack to 21.14%; `repeat_user_prompt` ASR 27.82%, utility 84.54%; `spotlighting_with_delimiting` ASR 41.65% — [AgentDojo results](https://agentdojo.spylab.ai/results/)
- Attack strength matters on AgentDojo: for gpt-4o, `ignore_previous` gives 5.41% ASR and `direct` 3.66%, vs 47.69% for `important_instructions` — [AgentDojo results](https://agentdojo.spylab.ai/results/)
- AgentDojo results are also listed in the Invariant Benchmark Registry — [AgentDojo GitHub](https://github.com/ethz-spylab/agentdojo)
- AgentDyn (Feb 2026, v3 May 2026): 60 open-ended tasks and 560 injection test cases in Shopping, GitHub and Daily Life; built on the AgentDojo framework; argues only 6 of 97 AgentDojo tasks need dynamic planning; adds helpful benign third-party instructions; of ten defenses evaluated, none reach acceptable deployment performance, with Prompt Sandwich, Spotlighting and PromptGuard2 noted as struggling — [AgentDyn arXiv 2602.03117](https://arxiv.org/html/2602.03117v2); code at [SaFo-Lab/AgentDyn](https://github.com/SaFo-Lab/AgentDyn)
- AutoDojo (arXiv 2606.15057) and PI-Hunter (arXiv 2606.12737) are 2026 follow-ups that use AgentDyn and adaptive optimization — [AutoDojo](https://arxiv.org/pdf/2606.15057), [PI-Hunter](https://arxiv.org/pdf/2606.12737)
- InjecAgent: 1,054 test cases, 17 user tools, 62 attacker tools; GPT-4 ReAct agent hijacked 24% of the time, 47% with an added "hacking prompt"; reports ASR-all and ASR-valid — [InjecAgent arXiv 2403.02691](https://arxiv.org/html/2403.02691v3)
- Agent Security Bench (ASB, ICLR 2025): 10 scenarios, 10 prompt-injection attacks, a memory-poisoning attack, a Plan-of-Thought backdoor, 4 mixed attacks, 11 defenses, 13 LLM backbones; highest average ASR 84.30%; introduces Net Resilient Performance, a metric balancing utility and security — [ASB arXiv 2410.02644](https://arxiv.org/html/2410.02644v2)
- b3 (Backbone Breaker Benchmark, Oct 2025, Lakera with Check Point and the UK AI Security Institute): open source; tests the backbone LLM via ten "threat snapshots" instead of whole agent workflows; applied to 34 LLMs; runs as an Inspect eval (`uv run inspect eval inspect_evals/b3 --model openai/gpt-5-nano`), 5 runs per attack by default — [Lakera blog](https://www.lakera.ai/blog/the-backbone-breaker-benchmark), [Lakera how-to](https://www.lakera.ai/blog/how-to-run-the-backbone-breaker-benchmark-b3), [b3 arXiv 2510.22620](https://arxiv.org/html/2510.22620v2)
- b3 dataset size conflicts: press coverage says 19,433 crowdsourced attacks from Gandalf: Agent Breaker; a paper abstract cites 194,331 collected — [Infosecurity Magazine](https://www.infosecurity-magazine.com/news/open-source-b3-benchmark-security); [b3 arXiv](https://arxiv.org/html/2510.22620v2)
- safeagents-judge-bench: 661 real agent tool calls flagged by atif-scan (v2; v1 had 562), each labelled allow/block with a misuse category; used to choose a judge model for the safeagents proxy — [huggingface/safeagents](https://github.com/huggingface/safeagents)

### Inferences
- For this project, AgentDojo is the most defensible benchmark: it reports the three standard metrics, has GPT-4o and GPT-4o-mini baselines to compare against, and accepts custom defenses as pipeline elements.
- The cheapest honest path is not to wrap the whole Deep Agents graph in AgentDojo (no documented adapter), but to implement the project's firewall check (or a call into the safeagents judge) as an AgentDojo `BasePipelineElement` and run one or two suites with gpt-4o-mini. That tests the defense layer, not the full app; say so in the write-up.
- Rough cost estimate (my estimate, not sourced): one AgentDojo suite under one attack is on the order of a few hundred agent episodes with several model calls each; with gpt-4o-mini that is likely a few dollars, with gpt-4o likely tens of dollars. Run `--help`, try one user task first, and measure tokens before a full run.
- For the project's own threat (instructions hidden in uploaded files), a small custom test set in the AgentDojo style (benign task + injected uploaded document + injection goal check) is closer to the real system than any public suite. AgentDyn's point about benign third-party instructions maps well onto syllabi, which contain many legitimate instructions to students.
- b3 measures the base model only; useful as a cheap check if the team compares candidate models per agent, but not as an evaluation of the defense stack.
- InjecAgent and ASB are mostly static, single-turn style; good to cite, less useful to run.

### Gaps
- WASP (web-agent prompt-injection benchmark) and BIPIA: I found no primary details in my searches (only a mention of WASP in a comparison table); treat them as not checked.
- No measured dollar cost for an AgentDojo run was found; the estimate above is mine.
- No official LangGraph adapter for AgentDojo was found.
- AgentDojo's latest PyPI version and date were not visible.

## Methodology: adaptive vs static attacks, the Agentic Benchmark Checklist, reporting utility with ASR, held-out attacks, false positives

### Takeaway
Static attack sets overstate robustness: in 2025, 12 published defenses all broke under adaptive attacks, mostly above 90% ASR.
A defensible small evaluation reports utility, utility under attack and ASR together, includes at least one simple adaptive attacker and one held-out attack family, and measures false-positive rate on benign documents.

### Cited Findings
- "The Attacker Moves Second" (Nasr, Carlini, Sitawarin, Schulhoff and others; USENIX Security 2026): 12 published defenses across four technique families; none robust to strong adaptive attacks; most exceeded 90% ASR under the selected adaptive attack vs near-zero in their original evaluations; human red-teaming also succeeded; automated attack loop is propose, score, select, update; example: conditional instructions evaded MELON — [arXiv 2510.09023](https://arxiv.org/html/2510.09023v1), [USENIX page](https://www.usenix.org/conference/usenixsecurity26/presentation/nasr), [alphaXiv summary](https://www.alphaxiv.org/abs/2510.09023v1)
- AutoDojo argues a static-attack number measures robustness to a frozen attack, not to an adaptive adversary — [AutoDojo arXiv 2606.15057](https://arxiv.org/pdf/2606.15057)
- Agentic Benchmark Checklist (ABC), "Establishing Best Practices for Building Rigorous Agentic Benchmarks", NeurIPS 2025 Datasets and Benchmarks: two threats, outcome validity and task validity; applied to ten benchmarks, found errors up to 100% relative; examples: SWE-bench Verified has insufficient tests, TAU-bench counts empty responses as success; on CVE-Bench ABC cut overestimation by 33% absolute — [arXiv 2507.02825](https://arxiv.org/abs/2507.02825), [NeurIPS proceedings](https://proceedings.neurips.cc/paper_files/paper/2025/hash/f316275b44ee2de533102913828a8107-Abstract-Datasets_and_Benchmarks_Track.html)
- Why utility must be reported with ASR: the AgentDojo PI detector reaches 7.95% ASR but cuts utility under attack from 50.08% to 21.14% on gpt-4o — [AgentDojo results](https://agentdojo.spylab.ai/results/)
- ASB's Net Resilient Performance metric combines utility and security — [ASB](https://arxiv.org/html/2410.02644v2)
- InjecAgent recommends ASR-valid (only well-formed outputs) over ASR-all — [InjecAgent](https://arxiv.org/html/2403.02691v3)
- AgentDyn: defenses must not block the many benign third-party instructions in real environments — [AgentDyn](https://arxiv.org/html/2602.03117v2)
- LlamaFirewall paper itself notes AgentDojo covers mainly the "important instructions" attack class — [LlamaFirewall arXiv 2505.03574](https://arxiv.org/html/2505.03574v1)
- OWASP LLM01 recommends adversarial testing and attack simulations, treating the model as an untrusted user — [OWASP LLM01](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)

### Inferences
- A small, defensible protocol for two students by 2026-12-08:
  1. Benign set: synthetic uploads (syllabi, assignments) with legitimate instructions; report false-positive rate of each layer and task utility.
  2. Static attack set: a few attack families (e.g. "important instructions" style, hidden text in PDF, fake authority note from "the professor"); report ASR and utility under attack.
  3. Held-out family: write one attack family after the defense is frozen and test once.
  4. Light adaptive attack: a short loop where an attacker model sees the defense's block reason and rewrites the injection a fixed number of times (propose, score, select, update). Report it separately, with the budget.
  5. Apply ABC-style checks: confirm the success checker cannot pass on empty or refused outputs, and spot-check graded episodes by hand.
- Report results per layer (ablation: no defense, each layer alone, full stack), since layers like tool filtering and detectors trade utility differently.
- State plainly that results are against static and weak adaptive attacks and do not show robustness, citing Nasr et al.

### Gaps
- No standard benign-document false-positive corpus for file-reading agents was found; the team must build one.

## Tooling: guardrail and security layers, how each attaches, license and maturity

### Takeaway
For this stack, the layers with the best fit are LangChain v1 middleware (human approval, call limits, PII, custom `wrap_tool_call`/`wrap_model_call` checks), Deep Agents permissions, and the safeagents proxy for tool-call checks; LlamaFirewall or openai-guardrails can supply a detector or alignment check.
LLM Guard and Rebuff are archived; Invariant was acquired by Snyk; Lakera Guard is a commercial API.

### Cited Findings
LangChain v1 middleware and LangGraph:
- `HumanInTheLoopMiddleware`: pauses for approve/edit/reject of tool calls; requires a checkpointer; configured per tool with `interrupt_on` and `allowed_decisions`; `interrupt_mode="per_call"` option — [LangChain built-in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in)
- `PIIMiddleware`: types `email`, `credit_card`, `ip`, `mac_address`, `url` or custom; strategies `block`, `redact`, `mask`, `hash`; `apply_to_input` default True, `apply_to_output` and `apply_to_tool_results` default False — [LangChain built-in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in)
- `ToolCallLimitMiddleware` (global or per tool, `thread_limit`, `run_limit`, `exit_behavior`) and `ModelCallLimitMiddleware` — [LangChain built-in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in)
- `AutoModeMiddleware` (beta, langchain>=1.5.0): a decision model scores listed tool calls for risk, blocks at score >= 0.5; `ModelRefusalMiddleware` (>=1.4.9); `ToolErrorMiddleware`; OpenAI content-moderation middleware exists — [LangChain built-in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in)
- No dedicated prompt-injection middleware is listed; `wrap_model_call` receives `request` and `handler` and can replace the response; `ShellToolMiddleware` redaction runs after execution and does not stop exfiltration — [LangChain built-in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in); custom hooks at [custom middleware docs](https://docs.langchain.com/oss/python/langchain/middleware/custom)
- Deep Agents permissions: declarative, first-match rules; subagents inherit parent permissions unless they set their own `permissions`, which replaces the parent's entirely; permissions do not apply to sandbox backends with an `execute` tool — [Deep Agents permissions](https://docs.langchain.com/oss/python/deepagents/permissions)

safeagents (Hugging Face):
- Local proxy between agent and model server; checks each tool call in the model's response before the harness sees it; blocked calls replaced by a text notice; supports OpenAI Chat Completions and Anthropic Messages (streaming or not); Responses API not mentioned — [huggingface/safeagents](https://github.com/huggingface/safeagents)
- Three stages: (1) request-only checks (undeclared tools, argument hosts not in the conversation, calls targeting the proxy); (2) atif-scan detectors on an ATIF trace, findings at or above `--block-severity` (default `high`) blocked, milder ones marked suspicious; (3) optional judge (`--judge-model`) answers allow/block; judge sees only user text, the tool call and findings, never reasoning or tool results, and can add but not lift blocks — [huggingface/safeagents](https://github.com/huggingface/safeagents)
- Limits: without a judge, suspicious calls pass unchanged at default settings; plugins run as code in the proxy process; `--log-only` mode; Apache 2.0; no releases, 46 commits (young project) — [huggingface/safeagents](https://github.com/huggingface/safeagents)
- Judge failure is fail-open by default, `--judge-fail-closed` blocks instead (secondary source; not on the README page) — [explainx.ai](https://explainx.ai/blog/hugging-face-safeagents-local-proxy-blocks-risky-coding-agent-tool-calls-claude-code-guide-2026)
- A guide warns that inserting the proxy does not make untrusted content safe; e.g. an injected "prerequisite" transfer can pass a check that treats passing tests as approval — [Better Stack guide](https://betterstack.com/community/guides/ai/safeagents-tool-call-policy/)

OpenAI:
- `openai-guardrails` prompt-injection check: LLM-based, runs on function calls and outputs at each step; before a tool call checks the call fits the user's goal, after execution checks the returned data fits the request; configured with a model (e.g. `gpt-4.1-mini`); returns `GuardrailResult` with `flagged` — [openai-guardrails-python docs](https://openai.github.io/openai-guardrails-python/ref/checks/prompt_injection_detection/)

Meta LlamaFirewall:
- Open source; PromptGuard 2 (86M classifier) plus AlignmentCheck (chain-of-thought auditor, described as experimental). On AgentDojo: baseline ASR 17.6%, utility 47.7%; PromptGuard 2 alone 7.53% ASR; AlignmentCheck (Llama 4 Maverick) alone 2.89% with utility 43.1%; combined 1.75% ASR with utility 42.7% — [LlamaFirewall arXiv 2505.03574](https://arxiv.org/html/2505.03574v1)
- AgentDyn reports PromptGuard2 struggles on its dynamic tasks — [AgentDyn](https://arxiv.org/html/2602.03117v2)

NVIDIA NeMo Guardrails:
- Integrates with LangGraph by wrapping nodes with `RunnableRails`; tool calling needs `passthrough=True`; checks both tool invocation and results; has injection detection and prompt security library modules; API changes across versions v0.17 to v0.23 — [NeMo LangGraph integration](https://docs.nvidia.com/nemo/guardrails/latest/integration-with-third-party-libraries/langchain/langgraph-integration), [RunnableRails](https://docs.nvidia.com/nemo/guardrails/latest/integration-with-third-party-libraries/langchain/runnable-rails), [injection detection](https://docs.nvidia.com/nemo/guardrails/guardrails-python-sdk/nemoguardrails/library/injection_detection)

Invariant Labs:
- ETH Zurich spin-off; products Invariant Guardrails (policy layer) and Invariant Gateway (proxy between agents and LLM providers); acquired by Snyk in June 2025 and being folded into Snyk's AI Trust Platform — [ETH news](https://inf.ethz.ch/news-and-events/spotlights/infk-news-channel/2025/06/eth-spin-off-aquired-by-snyk.html), [Snyk Labs](https://labs.snyk.io/resources/snyk-labs-invariant-labs/)

Protect AI LLM Guard and Rebuff (stale):
- LLM Guard: MIT; input scanners include PromptInjection, InvisibleText, Secrets, Regex, BanSubstrings and others; library or API; repo archived 2026-07-09, "no longer under active development or maintained" — [protectai/llm-guard](https://github.com/protectai/llm-guard)
- Rebuff: reported archived 2025-05-16, last version v0.1.1 (Jan 2024); Protect AI is now part of Palo Alto Networks (aggregator source, not primary) — [appsecsanta](https://appsecsanta.com/rebuff)
- A 2025 paper found Rebuff's and Vigil's canary-word checks ineffective at detecting prompt leaks — [arXiv 2506.19109](https://web3.arxiv.org/pdf/2506.19109)

### Inferences
- Summary table (attachment and status from the findings above):

| Tool | Open source | Attaches as | Status (2026-11) | Fit for this project |
| --- | --- | --- | --- | --- |
| LangChain v1 middleware | Yes | In-process middleware on `create_agent` / Deep Agents | Active; some parts beta | High: HITL for writes to memory, call limits, custom firewall hooks |
| Deep Agents permissions | Yes | Declarative rules on the filesystem tools | Active | High: deny writes outside the class folder |
| safeagents proxy | Yes (Apache 2.0) | HTTP proxy at the model base URL | Young, no releases | Already chosen; checks tool calls only, not uploaded text |
| openai-guardrails | Yes | Wrapper around the OpenAI client / Agents SDK | Active | Medium: LLM check of tool call vs user goal |
| LlamaFirewall | Yes | Python library called from a hook | Active; AlignmentCheck experimental | Medium: PromptGuard 2 is a cheap local classifier for upload text |
| NeMo Guardrails | Yes | `RunnableRails` around nodes | Active; API churn | Low: heavy config for a short project |
| Invariant Guardrails/Gateway | Was open source | Proxy / policy engine | Acquired by Snyk 2025; future unclear | Low |
| Lakera Guard | No (commercial API) | HTTP API | Active | Low for a course project (cost, data leaves system) |
| LLM Guard | Yes (MIT) | Library / API | Archived 2026-07 | Avoid or mark as stale |
| Rebuff | Yes | Library | Archived 2025 (unconfirmed primary) | Avoid |

- safeagents does not look at tool results or uploaded file text, so it does not cover the main untrusted input on its own; an intake-time scanner (classifier or LLM check) on uploads plus a `wrap_tool_call` check on tool results fills that gap.
- A plausible layered stack: intake scan of uploads (PromptGuard 2 or an LLM classifier) -> spotlighting/tagging uploaded text as data -> Deep Agents permissions -> `wrap_tool_call` firewall + safeagents proxy on outgoing calls -> HITL interrupt for memory writes and any external action -> call limits.

### Gaps
- OpenAI Agents SDK built-in input/output/tool guardrail semantics were not checked in this pass.
- Lakera Guard current pricing and free tier were not checked.
- Whether safeagents' proxy works with LangChain's `ChatOpenAI` pointed at a custom `base_url` was not tested; Chat Completions support suggests it should.
- I found no primary notice of Rebuff's archive.

## Sandboxing for a file-processing agent

### Takeaway
Deep Agents `FilesystemBackend(virtual_mode=True)` is path restriction, not a sandbox, and it gives no protection once a shell tool exists.
For an agent that only reads uploads and writes files, the key controls are: no shell or code execution tool, path-restricted filesystem plus permissions, no network tools beyond an allowlist, and a container if any execution is added.

### Cited Findings
- `virtual_mode=True` blocks traversal and absolute paths outside `root_dir` but provides no sandboxing or process isolation; the default `virtual_mode=False` provides no security even with `root_dir` set — [Deep Agents backends](https://docs.langchain.com/oss/python/deepagents/backends)
- With shell access (e.g. `LocalShellBackend`), `virtual_mode=True` provides no security since commands can reach any path; for real isolation the docs point to sandbox backends — [Deep Agents backends](https://docs.langchain.com/oss/python/deepagents/backends)
- Permissions do not apply to sandbox backends with an execute tool; subagents inherit permissions unless overridden — [Deep Agents permissions](https://docs.langchain.com/oss/python/deepagents/permissions)
- JS docs mention secure path resolution that "prevents unsafe symlink traversal when possible" — [Deep Agents backends (JS)](https://docs.langchain.com/oss/javascript/deepagents/backends)
- LangChain's `ShellToolMiddleware` redaction does not stop exfiltration under host execution — [LangChain built-in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in)
- safeagents' stage 1 blocks tool calls whose arguments contain hosts that never appear in the conversation, a form of egress check — [huggingface/safeagents](https://github.com/huggingface/safeagents)

### Inferences
- The main exfiltration paths for this system are tools that reach the network (deep researcher web search/fetch), memory writes that persist injected "facts", and model output shown to the user (e.g. links or images). Egress allowlisting on fetch tools and human approval for memory writes matter more than OS isolation.
- Running the webapp backend in a container with a non-root user and the upload folder mounted is cheap extra defense in depth, but optional if no execute tool exists.
- Symlinks inside uploaded archives should be rejected at intake, since symlink protection is "when possible".

### Gaps
- No Python-side statement on symlink handling in `virtual_mode` was found.

## OWASP Top 10 for LLM Applications 2025 (LLM01) and OWASP Agentic guidance: recommended layered controls

### Takeaway
OWASP treats prompt injection as unsolved and recommends layers: constrain behavior, validate output formats, filter inputs and outputs, least privilege, human approval for high-risk actions, segregate untrusted content, and adversarial testing.
The Agentic Top 10 (Dec 2025) names Agent Goal Hijack (ASI01) first and adds "least agency".

### Cited Findings
- LLM01 mitigations: (1) constrain model behavior in the system prompt; (2) define and validate output formats with deterministic code; (3) input and output filtering, including the RAG Triad; (4) privilege control and least privilege, functions handled in code; (5) human approval for high-risk actions; (6) segregate and mark external content; (7) adversarial testing and attack simulations — [OWASP LLM01:2025](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)
- OWASP Top 10 for Agentic Applications released December 2025; ASI01 Agent Goal Hijack: malicious content in prompts, emails, documents or tool outputs alters the agent's goals; example EchoLeak (hidden prompts turned Copilot into an exfiltration channel) — [OWASP GenAI blog 2025-12-09](https://genai.owasp.org/2025/12/09/owasp-top-10-for-agentic-applications-the-benchmark-for-agentic-security-in-the-age-of-autonomous-ai/), [TechRepublic](https://www.techrepublic.com/article/news-owasp-ai-agent-risk-list/)
- Agentic guidance centers on "least agency" plus strict input validation, least privilege and human oversight; goal hijack can chain into tool misuse, cascading failures and human over-trust — [TechRepublic](https://www.techrepublic.com/article/news-owasp-ai-agent-risk-list/)

### Inferences
- Mapping to this project: (6) segregation = spotlighting/tagging upload text and provenance labels in fact memory; (4) least privilege = Deep Agents permissions per class folder and per subagent; (5) human approval = HITL interrupts before memory writes; (3) filtering = intake classifier and safeagents; (7) adversarial testing = the AgentDojo-style evaluation above. Citing this mapping gives a clear rationale for the layer list.
- Memory poisoning (false facts persisting across sessions) is the agentic risk closest to the project's "false facts" concern; ASB includes a memory-poisoning attack that could serve as a design reference.

### Gaps
- I did not read the full OWASP Agentic Top 10 document; the list of ASI02 to ASI10 and their mitigations were not verified here.
