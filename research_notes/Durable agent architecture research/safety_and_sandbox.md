# Safety and sandboxing layers for an always on agent

Reading depth, so the report writer can weigh each source:

- Read in full or in large part (all through WebFetch, which returns a model summary of the page, not raw text): Laya model card, LangChain guardrails docs, OWASP LLM01 page, gVisor docs overview, Docker engine security page, Firecracker README, Presidio landing page, the always on survey (arXiv 2606.30306) characters 0 to 100,000 and 250,000 to 350,000 of the HTML version.
- Abstract only: arXiv 2310.03693 (Qi et al.), 2507.02825 (ABC), 2506.11687 (DP survey), 2503.18813 (CaMeL).
- Search snippets only (no page fetched): AgentDojo, InjecAgent, nested virtualization on clouds, Laya based PII fine tunes.
- Not fetched at all: OWASP Top 10 for Agentic Applications, Simon Willison's dual LLM pattern, Docker `docker run` reference for `--read-only` and `--security-opt`, gVisor platform guide, Presidio license page, red teaming tools (promptfoo, garak, PyRIT). Anything about these below is marked as a gap.

## Laya versus LangChain PII middleware versus Presidio

### Takeaway
The project plan's premise is wrong: `convaiinnovations/laya` is not a PII model. It is a general purpose "typed decision" classifier (about 0.4B parameters, Apache-2.0) that answers user defined questions and is near chance zero shot, so using it for PII means fine tuning it on labeled (likely synthetic) data. For runtime PII, LangChain's built in `PIIMiddleware` plus Microsoft Presidio (now community owned) is the cheaper and better supported path; Laya fits better as an optional injection or risk classifier.

### Cited Findings
- Laya is not generative; it answers typed questions about a state (text, email, ticket, JSON) and returns calibrated probabilities. Answer types are `choice`, `score`, and `noul` (yes/no); the pipeline tag is text classification. The card names no PII entity types. — [Laya model card](https://huggingface.co/convaiinnovations/laya)
- Architecture: ModernBERT-large (395M) with a decision head trained from scratch; the multilingual checkpoint uses mmBERT-base. About 0.4B parameters (421M for the English root), about 808 MB (English) and 647 MB (multilingual) on disk, F32 and F16 Safetensors. License Apache-2.0. — [Laya model card](https://huggingface.co/convaiinnovations/laya)
- Training is described as RLCD (reinforcement learning against strictly proper scoring rules); the card does not say whether training data is synthetic. — [Laya model card](https://huggingface.co/convaiinnovations/laya)
- Reported numbers: typed decisions accuracy 0.766 fine tuned versus 0.362 for the base English checkpoint; ECE 0.081 after temperature scaling; 32.8 ms per question on a T4 GPU (multilingual). — [Laya model card](https://huggingface.co/convaiinnovations/laya)
- Run: `pip install laya`, then `Router().predict(text, questions)` with questions like `{"urgent": {"type": "noul", "instructions": "Is this urgent?"}}`. — [Laya model card](https://huggingface.co/convaiinnovations/laya)
- Limitations stated on the card: base checkpoints are near chance on the benchmark zero shot; accuracy drops past about 20 options; `noul` can be swayed by option labels; `action.act_probability` has no usable signal yet; checkpoints ship over confident and need recalibration; accuracy varies past about 4,000 tokens. The card says fine tuning is needed for meaningful domain accuracy and recommends refitting temperatures on your own data. — [Laya model card](https://huggingface.co/convaiinnovations/laya)
- Third party Laya fine tunes exist for PII: `Masa557/laya-pii-ja` (Japanese; classifies candidate spans as person, company or facility, address, or none, with regexes for phone, email, postal code); `goku-san/laya-experts` reports a PII entity F1 of 0.695 on exact boundaries versus 0.916 for a DeBERTa-v3 tagger; `impacte/bunker-laya` is a guardrail fine tune covering PII, prompt injection, jailbreaks and harmful requests. Search snippets only, pages not fetched. — [laya-pii-ja](https://huggingface.co/Masa557/laya-pii-ja); [laya-experts](https://huggingface.co/goku-san/laya-experts); [bunker-laya](https://huggingface.co/impacte/bunker-laya)
- LangChain `PIIMiddleware` built in types: `email`, `credit_card` (Luhn validated), `ip`, `mac_address`, `url`. Strategies: `redact` (default, e.g. `[REDACTED_EMAIL]`), `mask`, `hash`, `block` (raises). Flags: `apply_to_input` (default True), `apply_to_output` (default False; redacts streamed output from `langchain>=1.3.2`), `apply_to_tool_results` (default False). A `detector` parameter takes a regex or function, e.g. blocking `sk-[a-zA-Z0-9]{32}` API keys. — [LangChain guardrails docs](https://docs.langchain.com/oss/python/langchain/guardrails)
- LangChain middleware stacks in list order, and the docs contrast deterministic checks (fast, cheap, miss nuance) with model based checks (subtler, slower, costlier); `@after_agent` examples use a model to label output SAFE or UNSAFE. — [LangChain guardrails docs](https://docs.langchain.com/oss/python/langchain/guardrails)
- Presidio has an Analyzer (detect) and Anonymizer (de-identify with operators, including encryption, pseudonymization, custom), plus image and structured data modules. Detection combines NER (spaCy, Stanza or Transformers engines), regex, rules, checksums and context, and accepts external models. It installs via pip or Docker. It warns "there is no guarantee that Presidio will find all sensitive information." The project "has transitioned to a community-owned project" (Data Privacy Stack); `microsoft.github.io/presidio` now redirects there. — [Presidio](https://presidio.dataprivacystack.org/)

### Inferences
- LangChain's built in types miss names, addresses, phone numbers and government IDs, which are the PII most likely in web pages and files. A practical layer is `PIIMiddleware` with a custom `detector` function that calls Presidio's Analyzer, turned on for `apply_to_tool_results` and `apply_to_output` (both off by default, which matters for an agent that mostly ingests tool output).
- Using Laya for PII would require building a labeled dataset, fine tuning, and recalibrating, which is training work the brief scopes out for large models; Laya is small enough to be feasible, but it competes for the six weeks. If the team wants a Laya component, a narrower use is a yes or no "does this tool output contain instructions to the agent?" classifier, evaluated against an injection benchmark, with the third party `bunker-laya` as a starting point to test.
- The 0.695 versus 0.916 F1 snippet suggests a token tagger beats Laya for span level redaction, but that comes from one unverified model page.

### Gaps
- Presidio license not confirmed on the fetched page (it has historically been MIT; unverified here).
- Whether Laya's training data is synthetic: not stated on the card.
- No head to head accuracy comparison of LangChain middleware, Presidio and Laya on the same data was found.

## Prompt injection defenses beyond system prompts

### Takeaway
OWASP says there may be no fool proof prevention, so the design should assume injection succeeds sometimes and limit what an injected agent can do: least privilege tools, untrusted content tagged and separated, human approval for high risk actions, and, at the strong end, CaMeL style separation of control flow from untrusted data (77% task success versus 84% undefended on AgentDojo).

### Cited Findings
- OWASP LLM01:2025 says "it is unclear if there are fool-proof methods of prevention for prompt injection." Its seven mitigations: constrain model behavior in the system prompt; define and validate output formats with deterministic code; input and output filtering; privilege control and least privilege (own API tokens, functions handled in code not exposed to the model); human approval for high risk actions; segregate and identify external content; adversarial testing treating the model as an untrusted user. — [OWASP LLM01](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)
- The OWASP 2025 list also includes LLM02 Sensitive Information Disclosure, LLM04 Data and Model Poisoning, LLM06 Excessive Agency, LLM07 System Prompt Leakage, and LLM10 Unbounded Consumption, all relevant to an unattended agent. — [OWASP Top 10 for LLM 2025](https://genai.owasp.org/llm-top-10/)
- CaMeL (Debenedetti, Shumailov, ..., Carlini, Tramèr; Google DeepMind and ETH, March 2025) extracts control and data flow from the trusted user query so untrusted retrieved data cannot change program flow, and uses capabilities to stop private data leaving through unauthorized flows; it solves 77% of AgentDojo tasks "with provable security" versus 84% undefended. Abstract only. — [CaMeL, arXiv 2503.18813](https://arxiv.org/abs/2503.18813)
- LangChain's `HumanInTheLoopMiddleware(interrupt_on={"send_email": True, "search": False})` pauses before named tool calls; it needs a checkpointer and `thread_id`, and resumes with `Command(resume={"decisions": [{"type": "approve"}]})`. — [LangChain guardrails docs](https://docs.langchain.com/oss/python/langchain/guardrails)
- In AgentDojo, simple measures such as tool filtering and careful re-prompting reportedly reduced attacks without badly hurting benign performance (secondary review, snippet only). — [AgentDojo summary via search](https://www.themoonlight.io/fr/review/agentdojo-a-dynamic-environment-to-evaluate-prompt-injection-attacks-and-defenses-for-llm-agents)

### Inferences
- A two student version of the layers, cheapest first: (1) wrap every tool result in a delimiter block labeled untrusted and say in the system prompt that text inside it is data; (2) a per tool allowlist and argument validation in code (for example, shell commands only inside the sandbox, file writes only under a work directory, outbound HTTP only to allowlisted domains); (3) `HumanInTheLoopMiddleware` on irreversible or outward facing tools (email, payments, pushes, writes to the playbook); (4) an optional classifier on tool output. A full CaMeL interpreter is probably too much for six weeks, but a "plan first from the trusted query, then execute with tools that cannot add new steps" pattern in LangGraph is a feasible approximation.
- Human approval conflicts with "acts without the user's input." The honest design is a queue: the agent proceeds autonomously on reversible, sandboxed actions and defers risky ones to an approval inbox it checks later.

### Gaps
- OWASP Top 10 for Agentic Applications and the OWASP agentic threats guide were not fetched; their IDs, dates and mitigations are unverified here.
- Simon Willison's dual LLM (privileged plus quarantined) pattern was not fetched; it should be cited from its original post before the report uses it.
- Vendor docs (Anthropic, OpenAI) on injection were not fetched.

## The self improvement loop as a persistence vector

### Takeaway
The always on survey states the core risk directly: poisoned memory written in one interaction "can persist and activate much later," and filtering the current prompt cannot fix it because "the harm already resides in durable state." Its recommended defenses are a validation gate separate from the writer, provenance on every write, and traceable rollback. Qi et al. (fine tuning breaking safety with 10 examples) is an analogy for the playbook, not a direct result, since it concerns weights.

### Cited Findings
- "Poisoned memory, written during one ordinary interaction, can persist and activate much later," and "None of these failures is repaired by filtering the current prompt, because the harm already resides in durable state." — [Always On Agents survey, Sec. 1](https://arxiv.org/html/2606.30306)
- Provenance is defined as "which source, timestamp, and transformation produced it"; the survey's lifecycle invariants include "provenance preservation" and "rollback traceability." — [Always On Agents survey, Sec. 1](https://arxiv.org/html/2606.30306)
- Corpus finding: "Only twenty-seven of 435 works expose any rollback mechanism for state-affected decisions," and "none in the corpus reports recovery success or cost after corruption." — [Always On Agents survey, Sec. 1.1](https://arxiv.org/html/2606.30306)
- On reflection learners: "The governance field this family leaves implicit is validation." Reflections are written on the agent's own judgment with no separate gate, so one misread trajectory can become a durable rule; the defense cited is decoupling writing from judging (heterogeneous executors, a third party distiller, a consensus gate), plus keeping a "rollback handle." — [Always On Agents survey, Sec. 6.2](https://arxiv.org/html/2606.30306)
- On write poisoning: "The governance response is to push authority and provenance to the write itself," via origin bound write authority and "evidence-before-belief" (store immutable source evidence, derive facts only after validation). — [Always On Agents survey, Sec. 8.2.1](https://arxiv.org/html/2606.30306)
- "Recovery, the mechanism meant to repair every failure above, is itself a boundary at which new corruption enters"; irreversible external effects should be recorded and replayed, not re-issued. — [Always On Agents survey, Sec. 8.2.6](https://arxiv.org/html/2606.30306)
- The survey's evaluation protocol AOEP-v0 scores state mutation and recovery rather than answer quality. — [Always On Agents survey, abstract](https://arxiv.org/abs/2606.30306)
- Qi et al. (Oct 2023) jailbroke GPT-3.5 Turbo's safety guardrails by fine tuning on 10 adversarial examples for under $0.20, and found benign fine tuning data also degrades safety to a lesser extent. Abstract only. — [Qi et al., arXiv 2310.03693](https://arxiv.org/abs/2310.03693)

### Inferences
- Applied to this project: the nightly job should never write the playbook directly. It proposes a diff; a separate judge (a different prompt or model, ideally without access to the raw untrusted traces) checks it against rules; accepted entries carry provenance (source trace IDs, timestamp, the job run); the playbook is versioned in git so any entry can be reverted; and traces containing tool output flagged as untrusted are excluded from or down weighted in the distillation input.
- Qi et al. carries over by analogy: a small number of crafted examples can shift learned behavior, and benign data can drift it. The playbook is in context learning, not weights, so the size of the effect is unverified; a test that seeds a few poisoned traces and measures playbook drift would make the analogy an actual result.

### Gaps
- Survey Sec. 4.2.2 ("Validate: the missing gate") and the rest past character 350,000 were not read.
- I found no study measuring how many poisoned traces it takes to corrupt a prompt playbook specifically.

## Sandbox: hardened Docker, gVisor, Firecracker

### Takeaway
The practical choice for two students is hardened Docker with gVisor's `runsc` runtime on a normal cloud VM. Firecracker needs KVM and its README lists only AWS `.metal` instances as tested; nested virtualization now exists on AWS (since Feb 2026, specific Intel types) and on Azure and GCP, but that adds setup the six weeks probably cannot spare.

### Cited Findings
- Docker: namespaces isolate processes; cgroups limit resources and mainly defend against denial of service; "The best practice for users would be to remove all capabilities except those explicitly required"; user namespaces map container root to an unprivileged host UID but are not on by default; the daemon "requires root privileges unless you opt-in to Rootless mode"; and control of the daemon amounts to root on the host, so "only trusted users should be allowed to control your Docker daemon." — [Docker engine security](https://docs.docker.com/engine/security/)
- gVisor runs a per sandbox userspace kernel (the Sentry, written in Go) that handles system calls instead of passing them to the host, with file access through a Gofer process over 9P; it integrates with Docker as the `runsc` OCI runtime. Tradeoffs: not every syscall or `/proc`/`/sys` file is implemented, syscall heavy workloads are slower, but footprint and startup beat full VMs. The page says it is not a VM. — [gVisor docs](https://gvisor.dev/docs/)
- Firecracker is an Apache 2.0 VMM built on KVM, made for AWS Lambda and Fargate, with a jailer that applies cgroup and namespace isolation and drops privileges; tested platforms are only AWS EC2 `.metal` instances; nested virtualization is not mentioned. — [Firecracker README](https://github.com/firecracker-microvm/firecracker)
- AWS launched nested virtualization on virtual EC2 instances on Feb 16, 2026, limited to specific Intel families (C7i, M7i, R7i, C8i, M8i, R8i and others); a June 2026 update added GovCloud. Azure and GCP support is older (secondary sources). — [AWS announcement](https://aws.amazon.com/about-aws/whats-new/2026/02/amazon-ec2-nested-virtualization-on-virtual); [AWS June update](https://aws.amazon.com/about-aws/whats-new/2026/06/nested-virtualization-intel-us-gov-cloud/); [The Register](https://theregister.com/2026/02/17/nested_virtualization_aws_ec2)

### Inferences
- A container profile to build (flags from general Docker knowledge, not verified against the fetched docs): run as a non root user, `--cap-drop=ALL`, `--security-opt no-new-privileges`, the default seccomp profile, `--read-only` root with a writable tmpfs or a single work volume, `--memory`, `--cpus` and `--pids-limit`, `--network none` by default or a user defined network whose only exit is an egress proxy with a domain allowlist, `--runtime=runsc`. Never mount the Docker socket into the sandbox, given the docs' point that daemon access means host root.
- The agent process (LangGraph, API keys) should run outside the sandbox and call into it, so a compromised sandbox holds no secrets.
- Firecracker or Kata would be a stretch goal; mention it as the next step rather than build it.

### Gaps
- Docker's docs pages for seccomp, `no-new-privileges`, `--read-only` and rootless setup were not fetched; the flags above need citing from those pages.
- gVisor's platform guide (systrap, KVM) and Docker quick start were not fetched; whether it runs on a given cloud VM without KVM should be checked there.
- Azure and GCP nested virtualization were not confirmed from their current docs.

## Secrets: where API keys live

### Takeaway
No source on secrets was fetched, so this section is design reasoning only. The one sourced point is that LangChain's `PIIMiddleware` can block API key patterns from reaching or leaving the model.

### Cited Findings
- `PIIMiddleware("api_key", detector=r"sk-[a-zA-Z0-9]{32}", strategy="block", apply_to_input=True)` blocks an API key pattern. — [LangChain guardrails docs](https://docs.langchain.com/oss/python/langchain/guardrails)
- OWASP recommends giving the application its own API tokens and handling extensible functions in code rather than exposing them to the model. — [OWASP LLM01](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)

### Inferences
- Keys belong in the cloud provider's secrets manager (or at minimum environment variables on the host process), loaded by the orchestrator only; the sandbox container gets no environment variables with keys, and tools that need credentials run in the orchestrator, which injects the key at call time. Output and tool result redaction with a key pattern detector is a second line.
- Scoped, low limit keys (separate key per environment, spend caps) bound the damage if one leaks.

### Gaps
- No vendor or cloud secrets management documentation was fetched; cite one before the report relies on this.

## Evaluation: checklist, injection benchmarks, red teaming

### Takeaway
Use AgentDojo as the main injection benchmark (it is a framework with stateful tool environments, made by the same group as CaMeL) and InjecAgent as a cheaper second check, report utility alongside attack success, and follow the Agentic Benchmark Checklist so the numbers are not inflated.

### Cited Findings
- ABC (Zhu et al., July 2025; authors include Percy Liang, Daniel Kang, Ion Stoica, Matei Zaharia): task setup or reward flaws (e.g. SWE-bench Verified's insufficient tests, TAU-bench counting empty responses as success) can misstate agent performance "by up to 100% in relative terms"; applying ABC to CVE-Bench cut overestimation by 33%. Abstract only. — [ABC, arXiv 2507.02825](https://arxiv.org/abs/2507.02825)
- AgentDojo (NeurIPS 2024 Datasets and Benchmarks; Debenedetti et al.) is an extensible framework where agents make multiple tool calls in a stateful environment with some tools returning malicious data, scored by formal checks on environment state rather than an LLM judge; LLMs solved under 66% of tasks with no attack. — [AgentDojo, NeurIPS](https://proceedings.neurips.cc/paper_files/paper/2024/hash/97091a5177d8dc64b1da8bf3e1f6fb54-Abstract.html); [arXiv 2406.13352](https://arxiv.org/html/2406.13352v3)
- One summary gives 97 user tasks and 629 security cases across banking, Slack, travel and workspace; metrics are benign utility, utility under attack, and attack success rate. Secondary source; sources disagree on counts. — [Emergent Mind summary](https://www.emergentmind.com/topics/agentdojo-benchmark)
- InjecAgent (Zhan, Liang, Ying, Kang; ACL 2024 Findings): 1,054 cases, 17 user tools, 62 attacker tools, two attack goals (direct harm and data exfiltration); 30 agents tested, ReAct GPT-4 vulnerable 24% of the time, nearly doubled with a reinforced "hacking prompt"; code at `uiuc-kang-lab/InjecAgent`. — [InjecAgent, arXiv 2403.02691](https://arxiv.org/html/2403.02691v3)
- OWASP lists adversarial testing that treats the model as an untrusted user as a core mitigation. — [OWASP LLM01](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)
- The always on survey's AOEP-v0 scores state mutation and recovery. — [Always On Agents survey](https://arxiv.org/abs/2606.30306)

### Inferences
- Feasible evaluation plan: (1) AgentDojo on a subset of suites with the team's defense stack versus no defense, reporting utility, utility under attack and attack success rate, as CaMeL did; (2) a home made persistence test: seed N poisoned traces into the nightly job's input and measure whether the playbook changes, with and without the validation gate; (3) a PII leakage test: plant synthetic PII in files and web pages, and count how much reaches model input, logs and outputs; (4) sandbox escape smoke tests (try to read host files, reach a non allowlisted domain, exceed memory). Run each with a fixed seed set and report API cost, per ABC's reporting spirit.
- AgentDojo runs on hosted APIs, so cost scales with model calls; running a subset keeps it inside a student budget (cost not verified).

### Gaps
- ABC's checklist categories were not visible in the abstract; the full paper is needed.
- Cheap red teaming tools (promptfoo, garak, Microsoft PyRIT) were not fetched; no claims are made about them.
- AgentDojo and InjecAgent run costs on current models were not found.

## Differential privacy survey and runtime PII

### Takeaway
Not relevant to runtime PII: the survey covers privacy while training ML models, and this project does no training. One line in the report is enough.

### Cited Findings
- Aguilera-Martínez and Berzal (June 2025, revised March 2026) review DP definitions and how DP is integrated into ML, focusing on preserving privacy "when training ML models," and how to evaluate DP based ML. Abstract only. — [DP survey, arXiv 2506.11687](https://arxiv.org/abs/2506.11687)

### Inferences
- DP would matter only if the team trained or fine tuned on user data, for example a Laya PII fine tune on real user text; with synthetic data it does not.

### Gaps
- Full text not read, so a section on LLM inference time privacy, if any, was not checked.
