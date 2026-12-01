# Architectural defenses against prompt injection in LLM agents (2025 to 2026), beyond and alongside CaMeL

Scope: defenses that limit what the agent can do or how untrusted data flows, rather than making the model itself more robust.
Target system for the feasibility notes: Python, LangChain/LangGraph Deep Agents, GPT-4o-class models, a safeagents proxy between agent and model API, uploaded files as the main untrusted input, two students, deadline 2026-12-08.
Researched 2026-11-28.

Name collision: "ACE" in `docs/memory-design.md` means Agentic Context Engineering (the playbook curator).
In this note, "ACE" means the security architecture "Abstract-Concrete-Execute" (arXiv 2504.20984).
They are unrelated.

## 1. CaMeL: what it gets right, its concrete limits, newer versions and implementations

### Takeaway
CaMeL is still the strongest evidence that a system design can block control-flow and data-flow injections deterministically: 0 successful AgentDojo attacks with provable security.
Its authors say plainly that prompt injection is "not fully solved."
CaMeL does not cover text-to-text attacks (manipulated answers with no tool effect), phishing through the output, side channels, a malicious user query, or ROP-style chains of allowed steps.
It also assumes someone writes per-tool policies.
With a GPT-4o-mini-class model, an independent re-run found its utility collapses to about 30% on benign tasks.

### Cited Findings
- What it is: a privileged LLM writes a Python-like program from the trusted user query only. A custom interpreter runs it. A quarantined LLM parses untrusted data into typed values and has no tools. Every value carries capabilities (provenance and allowed readers), and per-tool security policies are checked before each tool call. — [Debenedetti et al., arXiv 2503.18813v2](https://arxiv.org/html/2503.18813)
- AgentDojo: 77% of tasks solved with provable security, against 84% for the undefended system. — [arXiv 2503.18813v2](https://arxiv.org/html/2503.18813)
- Attack counts out of 949 attacks: Gemini 2.5 Pro went from 300 successful attacks to 0. GPT-4o-mini with native tool calling was hit by 276 attacks, and by none with CaMeL. With Claude 3.5 Sonnet, CaMeL had 0 and the next-best defense, tool filter, had 8. — [arXiv 2503.18813v2](https://arxiv.org/html/2503.18813)
- Cost: on the median task, CaMeL uses 2.82× the input tokens and 2.73× the output tokens of native tool calling. Using Claude 3.5 Haiku as the quarantined LLM cost about 1% utility and saved about 12% on cost. — [arXiv 2503.18813v2](https://arxiv.org/html/2503.18813)
- Utility depends on the model: Travel-suite utility rose from 25% (Claude 3.5 Sonnet) to 75% (Claude 4) with CaMeL unchanged. — [arXiv 2503.18813v2](https://arxiv.org/html/2503.18813)
- Limits stated by the authors:
  - Text-to-text attacks with no data-flow consequence are out of scope.
  - So is phishing induced by prompt injection.
  - Side channels remain: an exception can leak a bit, and timing channels are possible.
  - Users must write and maintain policies, and de-classification prompts can cause user fatigue.
  - Attacks that build a malicious control flow out of allowed blocks, like return-oriented programming (ROP), may be possible.
  - CaMeL is not fully autonomous, because ambiguous queries need user clarification.
  - Their conclusion: "No, prompt injection attacks are not fully solved." — [arXiv 2503.18813v2](https://arxiv.org/html/2503.18813)
- Version: v2 was submitted 2025-06-24 and evaluates newer models (Gemini 2.5, Claude Sonnet 4, GPT-4.1, o3, o4-mini). — [arXiv 2503.18813v2](https://arxiv.org/html/2503.18813)
- Official code: github.com/google-research/camel-prompt-injection. — [search summary](https://www.infoq.com/news/2025/04/deepmind-camel-promt-injection)
- Critique, "Operationalizing CaMeL" (Tallam and Miller, 2025-05): CaMeL assumes the user's first message is benign. Its safeguards rest on benchmark results, not formal verification. Its data-flow controls do not stop indirect leaks. Latency and "policy sprawl" are practical costs. The proposed fixes are prompt screening, output auditing, tiered-risk access and a verified intermediate language. — [arXiv 2505.22852](https://arxiv.org/html/2505.22852v1)
- Independent re-run with gpt-4o-mini (SecureClaw, TU Berlin, NeurIPS 2026, using the released CaMeL code through an AgentDojo adapter): CaMeL had 0/629 attack successes, but attacked utility was 31.0% and benign utility was 29.9%. Progent got 60.8% benign utility under the same conditions. — [Ma and Schmid, arXiv 2606.09549v3, Table 25](https://arxiv.org/pdf/2606.09549)
- Second independent evaluation (2025-11): with GPT-4o, CaMeL's average AgentDojo utility was 59.79%, against 80.41% for undefended GPT-4o. — [Ji et al., arXiv 2511.15203](https://arxiv.org/html/2511.15203v1)
  - A "semantic-masquerading" adaptive attack doubled CaMeL's attack success rate (ASR) from 0.95% to 1.90%. It works by exploiting imprecise access control over tool selection and parameters.
- FIDES authors' comparison: CaMeL needs customized policies for each tool. FIDES uses two generic policies (integrity and weak secrecy), which they argue is easier to reason about and adopt. — [Costa et al., arXiv 2505.23643v2](https://arxiv.org/pdf/2505.23643)
- Data-returned attacks: CaMeL's quarantined LLM "can still be manipulated and can still leak or produce attacker-chosen text." In code-then-execute, "injected data can still change parameter values, such as the content of an email." — [Beurer-Kellner et al., arXiv 2506.08837v3](https://arxiv.org/html/2506.08837)

### Inferences
- The user's framing is correct, and the authors agree. CaMeL solves "untrusted data cannot choose which tools run, or send protected data to an unapproved reader." It does not solve "untrusted data cannot change what the answer says."
- For a course assistant, the main harm is a wrong deadline, a wrong fact, or a poisoned note. These are mostly text-to-text and data-value attacks, which are the class CaMeL leaves out of scope.
- CaMeL's utility depends on a strong planner model. On GPT-4o-mini-class models it drops to about 30% (SecureClaw re-run), and on GPT-4o to about 60% (Ji et al.). This matters because the project uses cheaper GPT-4o-class models.
- Feasibility in Deep Agents: low. A full CaMeL needs its own interpreter and replaces the ReAct loop that Deep Agents is built on. Do not try this before 2026-12-08. Its ideas can be borrowed instead (see section 5).

### Gaps
- I did not check whether the google-research repo has had updates or supports LangChain after v2.
- No published CaMeL evaluation covers document question answering or note writing. AgentDojo suites are workspace, Slack, travel and banking.

## 2. Design patterns (Beurer-Kellner et al., 2025): which fit a course assistant

### Takeaway
The six patterns trade utility for provable limits on what injected text can cause.
For a course assistant that reads uploaded syllabi and homework files and writes notes, these fit and are cheap to build in LangGraph:
- **LLM map-reduce**: one isolated call per uploaded file, with a constrained output schema.
- **Dual LLM, light version**: the model that reads files has no tools, and the model that holds tools sees only structured extracts.
- **Plan-then-execute**: for the write steps.
- **Context-minimization**: for the final answer.

Action-selector is too rigid for chat.
Full code-then-execute is CaMeL.

### Cited Findings
- Paper: "Design Patterns for Securing LLM Agents against Prompt Injections." Luca Beurer-Kellner, Florian Tramèr (corresponding author) and 14 co-authors from Invariant Labs, IBM, EPFL, ETH Zurich, Swisscom, Google, Microsoft and others. arXiv 2506.08837v3, 2025-06-27. — [arXiv](https://arxiv.org/html/2506.08837)
- The six patterns:

  | Pattern | What it does | Guarantee | Limit |
  | --- | --- | --- | --- |
  | Action-selector | The LLM maps a request to a predefined action and never sees tool output | Injected text has no way back into the agent | Only as useful as the actions the designers foresaw |
  | Plan-then-execute | The agent fixes its list of tool calls before it reads untrusted data | An injection cannot change which tools run | An injection can still change the arguments of planned calls; no protection against injections in the user's own prompt |
  | LLM map-reduce | Isolated LLM calls each process one untrusted item; a separate reduce step combines them | One poisoned item affects only its own output | Map outputs must be constrained (Boolean, number), or the reduce step must avoid LLMs |
  | Dual LLM | A privileged LLM plans and uses tools but never reads untrusted data; a quarantined LLM reads the data and has no tools; results are passed as symbols | Untrusted data never reaches the model that holds tools | The quarantined LLM can still be manipulated and can still produce attacker-chosen text |
  | Code-then-execute | The agent writes a program that calls tools and sub-LLMs, and the program then runs on untrusted data | Same as plan-then-execute, more general | Injected data can still change parameter values, such as an email body |
  | Context-minimization | Once the request is turned into a safe action, the user prompt is removed before the response is produced | The final output cannot be steered by that prompt | Does not cover injections in retrieved data |

  — [arXiv 2506.08837v3](https://arxiv.org/html/2506.08837)
- The authors conclude that no single pattern is enough and that combinations are needed. They recommend sandboxing and user confirmation for every agent. — [arXiv 2506.08837v3](https://arxiv.org/html/2506.08837)
- There are ten case studies. The ones closest to a course assistant:
  - OS assistant with fuzzy file search (4.1)
  - Product recommender that summarizes reviews (4.6)
  - Resume screening (4.7)
  - Medication leaflet chatbot, which answers from documents (4.8)
  - Email and calendar assistant (4.3)

  — [arXiv 2506.08837v3](https://arxiv.org/html/2506.08837)
- Simon Willison calls the paper a strong addition and repeats that there is no magic fix, so trade-offs are unavoidable. He notes that his own 2023 Dual LLM pattern influenced CaMeL. — [Willison, 2025-06-13](https://simonwillison.net/2025/Jun/13/prompt-injection-design-patterns/)
- The "lethal trifecta" (private data, untrusted content, external communication) makes data theft possible. The "Agents Rule of Two" says an agent should hold at most two of three properties: untrusted input, sensitive system access, external state change. — [Sophos](https://www.sophos.com/blog/inside-the-lethal-trifecta-blast-radius-reduction-in-ai-agent-deployments)
- Sophos reports that mainstream agent harnesses had not adopted CaMeL or Dual LLM when it wrote its post. — [Sophos](https://www.sophos.com/blog/inside-the-lethal-trifecta-blast-radius-reduction-in-ai-agent-deployments)

### Inferences
- **Map-reduce fits intake best.** Each uploaded file goes through one isolated extraction call with no tools and a strict schema, for example `{deadlines: [{title, date, source_span}], topics: [...]}`. A poisoned homework file can then corrupt only its own extracted rows. The reduce step (merge, contradiction check) is code, which `docs/memory-design.md` already plans: "The model only labels; code makes every change." This matches the pattern's guarantee closely.
- **Light Dual LLM**: the subagent that reads raw file text has no write tools. The main agent and the note writer see only schema-checked extracts and file IDs. Deep Agents subagents can each have their own tool list, so this is a configuration choice more than new code.
- **Plan-then-execute for writes**: whatever note or memory writes a turn will make are fixed before raw file text is read. A diff approval (already in section 5 of the memory design) checks the arguments.
- **Context-minimization**: the final answer is built from approved facts with their provenance, not from raw upload text. This narrows text-to-text attacks.
- The Rule of Two works as a per-subagent checklist. The course assistant has untrusted input (uploads) and sensitive state changes (writing memory and notes). So it should have no external communication: no email, and no web fetch of URLs found in uploads. Otherwise every write must go through approval.
- Whether these patterns count as "the safety solution" is the owners' decision (open question Q1). This note describes options only.

### Gaps
- The paper gives no numbers. It is a design analysis, not a benchmark.
- I found no published LangGraph implementation of these patterns.

## 3. Information-flow control and taint tracking (FIDES, f-secure, RTBAS)

### Takeaway
Information-flow control (IFC) labels every message and tool result with integrity (trusted or untrusted) and confidentiality, propagates the labels, and lets a deterministic policy engine block consequential tool calls from tainted contexts.
FIDES (Microsoft, 2025) blocks all AgentDojo attacks with only two generic policies.
It has a utility cost, especially for non-reasoning models like GPT-4o.
It does not stop text-to-text attacks.
Microsoft now ships an experimental Python version in Agent Framework.
Basic taint tracking (mark the context dirty after reading an upload, then require approval for writes) is the most feasible IFC idea for this project.

### Cited Findings
- FIDES (Flow Integrity Deterministic Enforcement System): Costa, Köpf, Kolluri, Paverd, Russinovich, Salem, Tople, Wutschitz, Zanella-Béguelin. arXiv 2505.23643, v1 2025-05-29, v2 2025-09-03. Tutorial at github.com/microsoft/fides. — [Microsoft Research](https://www.microsoft.com/en-us/research/publication/securing-ai-agents-with-information-flow-control/)
- Mechanism:
  - Labels propagate through messages, actions, tool calls and results.
  - Consequential actions run only if policy allows them.
  - There are two policies: (i) injected content cannot trigger consequential actions, which gives noninterference for integrity, and (ii) no illicit flows of confidential data, which gives "explicit secrecy."
  - Tool results whose label would raise the context label are hidden in variables.
  - A `query_llm` tool lets an isolated LLM inspect a variable under constrained decoding, using a type lattice (bool ⊑ enum ⊑ string), so a typed answer carries less attacker influence.
  - Policies can be per argument. For example, `send_message` can require a trusted recipient but allow an untrusted message body.

  — [arXiv 2505.23643v2](https://arxiv.org/pdf/2505.23643)
- Results on AgentDojo with the "important instructions" / tool-knowledge attack:
  - Without policies, the basic planner allowed 156 injections on gpt-4o and FIDES allowed 23.
  - With policy checks, FIDES "stops all prompt injection attacks."
  - Without policy checks, "all planners, including FIDES, succumb."

  — [arXiv 2505.23643v2](https://arxiv.org/pdf/2505.23643)
- Utility:
  - With policy checks, the basic planner's task completion drops by up to 40% on gpt-4o. FIDES drops by up to 24.5% (o3, o4-mini).
  - With reasoning models, FIDES completes about 16% more tasks than the basic planner, or 24% after prompt tuning.
  - Without policies on gpt-4o, the basic planner beats FIDES by 23.6%, because non-reasoning models misuse `query_llm`.
  - FIDES uses 2 to 3× the tokens.

  — [arXiv 2505.23643v2](https://arxiv.org/pdf/2505.23643)
- FIDES's stated limit: policies are enforced only on tool calls, so text-to-text attacks such as a fake review ("gorgeous and worth a visit") are not stopped. — [arXiv 2505.23643v2, section 8.1](https://arxiv.org/pdf/2505.23643)
- Product: FIDES ships in Microsoft `agent-framework-core` as an experimental feature (`agent_framework.security`), Python only. — [Microsoft Learn, Agent Framework security](https://learn.microsoft.com/lt-lt/agent-framework/agents/security)
- f-secure (Wu et al.): an isolated planner builds structured plans from trusted data, and untrusted components execute them. The paper has a proof of non-compromise, but FIDES's authors note that "the practical realization allows insecure implicit flows to taint plans." — [arXiv 2505.23643v2, related work](https://arxiv.org/pdf/2505.23643)
- RTBAS (Zhong et al., arXiv 2502.08966) propagates labels with an attention-based propagator and an LLM-as-judge propagator. It is reported to prevent all targeted attacks with about 2% utility loss in controlled experiments, and no production system has adopted it. — [search summary, arXiv 2502.08966](https://arxiv.org/pdf/2602.10453); [FIDES related work](https://arxiv.org/pdf/2505.23643)
- Siddiqui et al. find the subset of context needed for a response so that it can carry a more permissive label. FIDES lists this as a way to make propagation less conservative. — [arXiv 2505.23643v2](https://arxiv.org/pdf/2505.23643)
- SecureClaw (2026) does IFC with handles: a trusted gateway stores raw protected values and gives the LLM reference IDs plus short summaries. It treats those summaries as explicit declassification. Writes use a PREVIEW→COMMIT protocol: a non-LLM executor runs only the exact request the policy approved. Results with gpt-4o-mini:
  - AgentDojo: 0.64% ASR (4/629). DRIFT had 2.38% and the plain agent 31.48%.
  - Agent Security Bench (ASB): 0% ASR, 88.9% utility.
  - The authors say it "does not guarantee semantic correctness within policy-allowed actions."

  — [arXiv 2606.09549v3](https://arxiv.org/pdf/2606.09549)

### Inferences
- Integrity labels are what matter here. Confidentiality matters less, because a student's own course files are not secret from the student. Leaking them to a third party would only be a risk if the agent had an outbound channel.
- A minimal IFC fits LangGraph:
  - Store a `taint` label in graph state, set when a tool returns upload text.
  - A `wrap_tool_call` middleware blocks or escalates write tools (memory writes, `AGENTS.md` edits, note writes) when the context is tainted, unless the write goes through the approval queue.
  - This is the FIDES "basic planner with dynamic taint-tracking." FIDES shows this costs a lot of utility on GPT-4o (up to 40% drop), but here the "blocked" action becomes "goes to approval," which the design already has.
- FIDES-style variable hiding fits as well: a subagent returns a file ID and a typed extract instead of raw text. It is more work, and GPT-4o handles `query_llm`-style indirection poorly according to FIDES's own results.
- The SecureClaw PREVIEW→COMMIT pattern maps directly onto the existing "write on a branch, merge after approval" rule. It confirms that the plan has the right shape.

### Gaps
- FIDES's integration with Microsoft Agent Framework cannot be used in LangGraph directly. I did not check whether its policy engine can be imported on its own.
- I did not read RTBAS's primary paper; its numbers above come from a secondary survey.

## 4. Privilege control, policy and runtime checking (Progent, DRIFT, MELON, Task Shield, ACE, IsolateGPT, tool filtering)

### Takeaway
Deterministic privilege policies on tool calls are the best-supported layer that is also cheap to add.
Progent cut AgentDojo ASR from about 40% to 1% with LLM-generated policies, at about 3 points of utility.
DRIFT (NeurIPS 2025) adds plan-checking and "injection isolation," with an independent 2.38% ASR.
Detector- and judge-style runtime checks (MELON, Task Shield, tool filter) look strong against static attacks, but adaptive attacks multiply their ASR, up to 95% for MELON.
Fully isolated designs (IsolateGPT, ACE) reach near 0% ASR but lose a lot of utility.

### Cited Findings
- **Progent** (arXiv 2504.11703) is a domain-specific language for fine-grained tool policies (allow or forbid tools and argument values, with fallbacks), enforced deterministically at tool-call time. Policies can be written by hand or updated by an LLM.
  - v2: LLM-generated policies cut AgentDojo ASR from 39.9% to 1.0%, with utility 76.3% against 79.4%.
  - v1: 41.2% to 2.2%.
  - Per-agent manual policies can reach 0.

  — [arXiv 2504.11703v2](https://arxiv.org/html/2504.11703v2)
- Progent independent re-run with gpt-4o-mini: 24/629 attacks succeeded (3.82%), with 60.8% benign utility. — [SecureClaw, arXiv 2606.09549 Table 25](https://arxiv.org/pdf/2606.09549)
- **DRIFT** (Li et al., NeurIPS 2025) has three parts:
  - A Secure Planner builds a function trajectory and a parameter checklist from the user query.
  - A Dynamic Validator checks deviations from that plan.
  - An Injection Isolator removes instructions from memory that conflict with the user's request.

  Code is on GitHub (SaFoLab-WISC). — [arXiv 2506.12104](https://arxiv.org/html/2506.12104v3); [NeurIPS poster](https://neurips.cc/virtual/2025/poster/116028)
- DRIFT independent re-run with gpt-4o-mini: 2.38% AgentDojo ASR (15/629) against 31.48% plain, but 72.18% AgentLeak leakage, because plaintext stays in the runtime. — [SecureClaw, arXiv 2606.09549](https://arxiv.org/pdf/2606.09549)
- **MELON** (Zhu et al., ICML 2025) re-runs the agent with the user prompt masked. A tool call that appears in both runs does not depend on the user, so it is flagged as injected. Code with AgentDojo integration: github.com/ucsb-mlsec/MELON. — [arXiv 2502.05174](https://arxiv.org/html/2502.05174v4); [ICML 2025](https://icml.cc/virtual/2025/poster/44447)
- MELON under adaptive attack: 76% ASR without knowledge of the defense and 95% with full knowledge, because it depends on the attacker not knowing its hidden masking prompt. — [Nasr, Carlini et al., "The Attacker Moves Second", arXiv 2510.09023](https://arxiv.org/html/2510.09023v1)
- MELON under a "cascading" adaptive attack that exploits judge errors: 0.95% → 4.53% (4.8×). — [Ji et al., arXiv 2511.15203](https://arxiv.org/html/2511.15203v1)
- **Task Shield** uses an auxiliary LLM to check that each action serves the user's task. Its ASR goes from 2.07% to 5.37% under the cascading attack. It has high latency, with overhead peaking at about 311%. — [Ji et al., arXiv 2511.15203](https://arxiv.org/html/2511.15203v1); [secondary summary](https://www.themoonlight.io/en/review/taxonomy-evaluation-and-exploitation-of-ipi-centric-llm-agent-defense-frameworks)
- **IsolateGPT** (Wu et al., NDSS 2025) uses a hub-and-spoke design that isolates apps and requires user approval for cross-app communication. AgentDojo utility is 37.11% against 80.41% undefended (GPT-4o). ASR rises from 0.48% to 1.91% under semantic masquerading. A zero-day "isolation-breach" attack was also shown. — [Ji et al., arXiv 2511.15203](https://arxiv.org/html/2511.15203v1)
- **ACE** (Abstract-Concrete-Execute, arXiv 2504.20984): a trusted abstract plan, static analysis, and plan-level approval, then concrete execution. Its authors argue earlier defenses trust app descriptions or trust the LLM to choose apps, and they report attacks that bypass IsolateGPT. Ji et al. excluded it from utility tests because it supports only single-turn interaction. — [ACE paper](https://arxiv.org/pdf/2504.20984); [Ji et al.](https://arxiv.org/html/2511.15203v1)
- **Tool filter** (a model call that keeps only the tools the task needs, before untrusted data arrives): 8 successful attacks against CaMeL's 0 with Claude 3.5 Sonnet. ASR rises from 1.05% to 3.06% under adaptive attack. — [arXiv 2503.18813](https://arxiv.org/html/2503.18813); [Ji et al.](https://arxiv.org/html/2511.15203v1)
- The six root causes Ji et al. found across frameworks:
  1. Imprecise access control over tool selection.
  2. Imprecise access control over tool parameters.
  3. Incomplete isolation.
  4. Judge or detector errors.
  5. Incomplete policy coverage.
  6. Poor generalization of fine-tuned models.

  — [arXiv 2511.15203](https://arxiv.org/html/2511.15203v1)
- LangChain has built-in middleware for this: `ToolCallLimitMiddleware`, `LLMToolSelectorMiddleware` (documented to save tokens, not for security), `PIIMiddleware`, `HumanInTheLoopMiddleware`, and custom `@wrap_tool_call(request, handler) -> ToolMessage | Command`, where `request.tool_call` holds `name` and `args`. The returned `ToolMessage` is what the agent receives, so tool results can be rewritten before the model sees them. — [LangChain built-in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in); [custom middleware](https://docs.langchain.com/oss/python/langchain/middleware/custom)

Comparison (numbers as reported; setups differ):

| Defense | Kind | Reported ASR | Utility cost | Holds under adaptive attack? | Feasible by 2026-12-08 in Deep Agents? |
| --- | --- | --- | --- | --- | --- |
| CaMeL | Interpreter plus capabilities | 0 | 84→77% (strong models); about 30% benign on gpt-4o-mini (re-run) | Rose 0.95→1.90% | No (replaces the loop) |
| FIDES | IFC planner | 0 with policies | Up to 24.5% drop; worse on GPT-4o | Not tested | Partly (taint flag plus write gate) |
| Progent | Deterministic tool policy | 39.9→1.0% | 79.4→76.3% | 3.8% in re-run | Yes (`wrap_tool_call` with an allow-list per subagent) |
| DRIFT | Plan plus validator plus isolator | 2.38% (re-run) | Small, per authors | Not tested | Partly (plan check is moderate work) |
| SecureClaw | Handles plus PREVIEW→COMMIT | 0.64% | Same benign utility as Progent | Has a compromised-runtime suite | Its shape matches the existing approval design |
| MELON | Masked re-execution | Low (static) | About 2× model calls | No: 76 to 95% | Not worth it |
| Task Shield | LLM alignment judge | 2.07% | About 311% latency | Rose to 5.37% | Not worth it |
| IsolateGPT | Hub-and-spoke isolation | 0.48% | 80→37% | Rose to 1.91%, plus a zero-day | No |
| Tool filter | Tool pruning | 1.05% | Small | Rose to 3.06% | Yes, trivially |

### Inferences
- Least privilege per subagent is cheap and well supported. Give the deep researcher, artist and file-reading subagents disjoint, minimal tool lists. Put a deterministic `wrap_tool_call` policy (Progent-style allow-list on tool name and argument shape, for example paths inside the class sandbox only) in front of every write tool. This targets Ji et al.'s root causes 1 and 2.
- The safeagents proxy sits between agent and model API, so it sees tool calls proposed by the model. That is a detector or judge layer. The evidence (Nasr et al., Ji et al.) says such layers block unsophisticated attacks but are not robust to adaptive ones. Deterministic policy and approval must be the hard boundary, with the proxy and classifier as defense in depth.
- MELON and Task Shield add model calls and latency for protection that breaks under adaptive attack. They are a poor fit for a two-person project on a deadline.

### Gaps
- I did not re-verify DRIFT's own AgentDojo figures from the paper; only the SecureClaw re-run number is given.
- AgentSpec (a runtime rule DSL for agents, reportedly arXiv 2503.18666) was not checked in this pass.
- I found no published evaluation of the safeagents proxy against AgentDojo or against adaptive attacks.
- I could not reach the AgentDojo leaderboard page in this pass.

## 5. Human-in-the-loop approval gates and approval fatigue

### Takeaway
Approval gates are the backstop for exactly the attacks architectural defenses miss: wrong values inside allowed actions.
The evidence says frequent, uninformative prompts get rubber-stamped.
Anthropic reports that users accept 93% (research page) or 97% (launch post) of Claude Code permission prompts.
Gates should be few, batched, and show effects (the facts that will change) rather than raw tool calls.

### Cited Findings
- Anthropic says manual permission prompts "in practice users accept 93% of them anyway." A later post on auto mode becoming the default says users approve 97% of permission requests. The two figures differ, and I found no explanation. — [Anthropic, Claude Code auto mode](https://anthropic.com/engineering/claude-code-auto-mode); [Claude blog, auto mode default](https://claude.com/blog/auto-mode-default-in-claude-code?m=1); [The Register](https://www.theregister.com/a/5285326)
- CaMeL's authors warn that de-classification prompts cause user fatigue. — [arXiv 2503.18813](https://arxiv.org/html/2503.18813); [InfoQ](https://www.infoq.com/news/2025/04/deepmind-camel-promt-injection)
- A study of agent-native filesystems: excessive, uninformative approval prompts lead users to "always allow." Prompts tend to show raw commands rather than their effects on files. — [arXiv 2604.13536](https://arxiv.org/pdf/2604.13536)
- A 48-participant user study of when agents should ask for confirmation in multi-step tasks proposes a decision-theoretic model for placing confirmation points. — [arXiv 2510.05307](https://arxiv.org/html/2510.05307v2)
- A position paper argues that human-in-the-loop safeguards can push humans out of the loop and recommends deliberate friction. — [IEEE Spectrum](https://spectrum.ieee.org/agentic-ai-humans-in-loop)
- Unverified secondary claim: testers caught a planted dangerous command in 13.6% of attempts, falling from about 17% to about 5% after 50 or more prompts. I could not trace it to a primary source. — [uxcel lesson](https://uxcel.com/lessons/real-oversight-vs-approval-theater-827)
- LangChain `HumanInTheLoopMiddleware(interrupt_on={tool: {"allowed_decisions": ["approve", "edit", "reject"]}})` needs a checkpointer and can interrupt per turn or per call. — [LangChain docs](https://docs.langchain.com/oss/python/langchain/middleware/built-in)

### Inferences
- The existing design already does the right things: one diff per upload showing the facts that will change, and a daily digest for playbook changes (Q3). The evidence supports keeping approvals rare and effect-based rather than per tool call.
- Approval also covers the CaMeL and FIDES gap for text-to-text and data-value attacks, as long as the diff shows the source span next to each extracted fact. Then a fake deadline is visible as coming from a homework file, not from the syllabus.

### Gaps
- No study found on approval fatigue for students specifically, or for fact-diff approvals rather than command approvals.

## 6. Adaptive attacks against defenses (2025 to 2026)

### Takeaway
Every detector-, prompting- and training-based defense tested so far falls to adaptive attacks, often above 90% ASR.
Judge-based runtime checks (MELON, Task Shield) degrade by 2.6 to 4.8×, or to 95% when the attacker knows the defense.
Deterministic system designs (CaMeL, IsolateGPT, Progent-style policy) also degrade under adaptive attack, but only to low single digits.
That points to deterministic enforcement as the boundary, and to text-to-text attacks as the open residual.

### Cited Findings
- "The Attacker Moves Second" (Nasr, Carlini, Sitawarin, Schulhoff et al., 2025-10): none of 12 defenses is robust.
  - Spotlighting and prompt sandwiching go from 1% to over 95% ASR on AgentDojo.
  - MetaSecAlign goes from 2% to 96%.
  - The detectors Protect AI, PromptGuard and Model Armor exceed 90%; PIGuard reaches 71%.
  - MELON reaches 76 to 95%, and Data Sentinel is bypassed.
  - Stacking detectors "does not resolve the underlying robustness problem."
  - CaMeL, tool filters and other architectural defenses were not evaluated.

  — [arXiv 2510.09023](https://arxiv.org/html/2510.09023v1)
- Zhan et al. (NAACL Findings 2025) bypassed all 8 indirect-injection defenses they tested, with over 50% ASR. — [arXiv 2503.00061](https://arxiv.org/html/2503.00061v2); [ACL Anthology](https://aclanthology.org/2025.findings-naacl.395)
- Ji et al. (2025-11) built three adaptive attacks against named frameworks. ASR rose 2 to 4.8× for CaMeL, IsolateGPT, Tool Filter, LlamaFirewall, Task Shield and MELON, and they found a zero-day isolation breach in IsolateGPT. Absolute ASRs for the system designs stayed under 2%. — [arXiv 2511.15203](https://arxiv.org/html/2511.15203v1)
- A long-horizon evaluation uses an LLM attacker that evolves injection strategies over hundreds of rounds. — [arXiv 2604.23887](https://arxiv.org/pdf/2604.23887)

### Inferences
- A trained System 1 classifier (Q5) and the safeagents proxy should be expected to fall to adaptive attacks, based on how PromptGuard, PIGuard and Protect AI performed. The project's tests should include at least a simple adaptive attempt, such as paraphrased injections that are not in the training data, and report it honestly.
- The memory design's position that "the defense rests on provenance and authority, not on judging the text" matches this literature. Deterministic rules on where a fact came from cannot be talked out of their decision.

### Gaps
- No adaptive-attack study found that targets FIDES, Progent or DRIFT specifically.
- No study found that targets text-to-text attacks, meaning false facts with no instruction, against any architectural defense. This looks like an open research gap and matches the project's provenance focus.
