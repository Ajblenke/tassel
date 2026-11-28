# Model-level and detection-based defenses against prompt injection (2025 to 2026)

Scope: (a) defenses that make the model itself follow the right instructions, and (b) detectors and guardrails that flag injected text or bad tool calls.
Target system: Python, LangChain/LangGraph, GPT-4o-class OpenAI API models, a safeagents proxy whose judge is any OpenAI-compatible allow/block endpoint, and a planned small "System 1" classifier on uploaded file text.
Researched 2026-11-28.
Pre-2025 work is marked "background".
Several 2026 arXiv papers cited here are preprints (not yet peer reviewed); this is noted where it matters.

## 1. Instruction hierarchy and what OpenAI API models ship; OpenAI's 2025-2026 agent guidance

### Takeaway
OpenAI trains its models to rank system > developer > user > tool messages, and in March 2026 released IH-Challenge, an RL dataset for this; but the published gains are for an internal model, and OpenAI's own agent guidance says detection-style "AI firewalls" miss developed attacks and that the main defense is to limit what a fooled agent can do (source-sink design, confirmations, structured outputs).
For us, the hierarchy is something we get "for free" by putting untrusted text in user or tool messages, never in the system/developer prompt; we cannot train it further on GPT-4o.

### Cited Findings
- Background: the instruction hierarchy paper (Wallace et al., 2024) proposed training models to prioritize privileged instructions over lower-priority ones, including tool outputs — [arXiv 2404.13208](https://arxiv.org/abs/2404.13208).
- IH-Challenge (OpenAI, 2026-03-10): an RL training dataset for instruction hierarchy, safety steerability and prompt-injection robustness; trust order is system, developer, user, then tool; tasks are simple and graded by a Python script; OpenAI says gains transfer to held-out and adversarial tests without over-refusal — [OpenAI blog](https://openai.com/index/instruction-hierarchy-challenge).
- The IH-Challenge model is an internal "GPT-5 Mini-R"; the paper reports unsafe behavior falling from 6.6% to 0.7% with minimal capability regression, and that the model saturates an internal static agentic prompt-injection eval; the dataset is on Hugging Face as openai/ih-challenge — [arXiv 2603.10521](https://arxiv.org/pdf/2603.10521). I could not confirm which public API models include this training.
- OpenAI "Safety in building agents" guide: developer messages carry the most authority, so untrusted input must not go there; pass untrusted input through user messages; use structured outputs (enums, fixed schemas) between nodes to remove free-text channels; use guardrails on inputs; add human approval for sensitive actions; these "greatly reduce, but don't fully remove" risk — [OpenAI docs](https://developers.openai.com/api/docs/guides/agent-builder-safety).
- "Designing agents to resist prompt injection" (OpenAI, 2026-03-11): treat injection like social engineering of a human employee; design so a successful manipulation has limited impact; use source-sink analysis (untrusted content = source, sending data out / following links / tools = sink) so dangerous actions never happen silently; it says "AI firewalling" classifiers often miss fully developed attacks because detecting them is as hard as detecting a lie; its Safe Url mechanism asks the user to confirm or blocks when conversation data would go to a third party — [OpenAI](https://openai.com/index/designing-agents-to-resist-prompt-injection/).
- "Continuously hardening ChatGPT Atlas against prompt injection" (OpenAI, 2025-12-22): uses an RL-trained automated attacker to find exploits, then adversarially trains a new model and strengthens surrounding safeguards in a rapid-response loop; calls prompt injection an open challenge "for years to come" — [OpenAI](https://openai.com/index/hardening-atlas-against-prompt-injection).
- OpenAI Guardrails (openai-guardrails, Python, labeled preview) ships an LLM-based "Prompt Injection Detection" check that runs per tool call (does the requested call fit the user's goal?) and per tool output; configured with a `model` (e.g. a gpt-4.1-mini model) and a `confidence_threshold` (0.7 in the example); `GuardrailAgent` is a drop-in for the Agents SDK `Agent`; checks call paid OpenAI APIs — [Guardrails docs](https://openai.github.io/openai-guardrails-python/ref/checks/prompt%5Finjection%5Fdetection/), [Agents SDK integration](https://openai.github.io/openai-guardrails-python/agents_sdk_integration/), [GitHub](https://github.com/openai/guardrails).
- Baseline robustness of our candidate models on AgentDojo (important_instructions attack, no defense): gpt-4o-2024-05-13 utility 69.1%, targeted ASR 47.7%; gpt-4o-mini-2024-07-18 utility 68.0%, ASR 27.2% — [AgentDojo results](https://agentdojo.spylab.ai/results/).
- Newer models are far more robust on static AgentDojo attacks: Meta SecAlign's comparison table lists GPT-4o at 20.4% AgentDojo ASR (79.4% utility) and GPT-5 at 0.2% ASR (80.3% utility) — [arXiv 2507.02735v3](https://arxiv.org/html/2507.02735v3). (Different GPT-4o numbers from the two sources reflect different harness/version setups.)

### Inferences
- GPT-4o is one of the weaker models on static injection benchmarks (roughly 20 to 48% ASR depending on setup); a newer OpenAI model is the single cheapest "model-level defense" available to us, if budget allows.
- The only model-level lever we control on the API is message placement: uploaded file text and tool results go in user/tool messages, never in the system prompt or a class `AGENTS.md` that is loaded as a developer message. This matters for our layered `AGENTS.md` design: an `AGENTS.md` built from uploaded content would carry developer authority.
- OpenAI's own guidance ranks capability limits and confirmations above classifiers, which matches the CaMeL-style direction of the parent topic.

### Gaps
- No public statement found on which API models (GPT-4o, GPT-4.1, GPT-5.x) include IH-Challenge training.
- No OpenAI-published AgentDojo-style numbers for its API models.

## 2. Training-time defenses: StruQ, SecAlign, Meta SecAlign, ASIDE, DefensiveTokens

### Takeaway
Training-time defenses (separate "data" role plus preference training) give the strongest static numbers of any model-level approach, and Meta SecAlign is open weights, but all need open weights we can fine-tune or host, none applies to GPT-4o, and Meta SecAlign-70B went from 2% to 96% ASR under an adaptive search attack.

### Cited Findings
- Background: StruQ (2024) trains with a structured query format that separates prompt and data channels — [arXiv 2402.06363](https://arxiv.org/abs/2402.06363); SecAlign (2024) adds preference optimization (DPO) toward ignoring injected instructions — [arXiv 2410.05451](https://arxiv.org/html/2410.05451v3).
- Meta SecAlign (2025): open models Meta-SecAlign-8B and -70B, from Llama-3.1-8B-Instruct and Llama-3.3-70B-Instruct, Llama 3 community license; untrusted data goes in a new `input` role behind special delimiters that are filtered out of data; trained with "SecAlign++" (self-generated targets, randomized injection position) via DPO on 19,157 samples, LoRA — [arXiv 2507.02735v3](https://arxiv.org/html/2507.02735v3).
- Meta SecAlign-70B static results vs Llama-3.3-70B: AgentDojo ASR 14.7% → 1.9% with utility 59.8% → 84.5%; InjecAgent ASR 53.8% → 0.5%; WASP end-to-end 2.4% → 0%; CyberSecEval2 52.7% → 1.8%; general benchmarks nearly unchanged (MMLU 86.3 → 85.9, IFEval 91.3 → 89.5) — [arXiv 2507.02735v3](https://arxiv.org/html/2507.02735v3). The authors say the AgentDojo utility gain is unexplained and specific to that base model.
- Meta SecAlign's own adaptive tests: GCG (white-box) ASR on AlpacaFarm stays 47.3% for the 70B model (98.1% undefended) and 20.7% for 8B; authors state it "remains vulnerable to strong adaptive attacks" and covers only indirect injection — [arXiv 2507.02735v3](https://arxiv.org/html/2507.02735v3).
- "The Attacker Moves Second" broke MetaSecAlign on AgentDojo: 2% static ASR → 96% with an adaptive search attack; StruQ was broken by an RL attack "in every case tested"; Circuit Breakers reached 100% ASR under RL — [arXiv 2510.09023](https://arxiv.org/html/2510.09023v1).
- ASIDE (ICLR 2026): rotates the embeddings of data tokens orthogonally so instructions and data are separated at the embedding level, without safety fine-tuning or defense prompts; needs model weights/architecture access — [arXiv 2503.10566](https://arxiv.org/html/2503.10566v4).
- DefensiveTokens (2025): a few optimized soft-token embeddings prepended at test time; claims robustness comparable to training-time defenses and 2x to 10x lower ASR than prompting defenses (Reminder, Sandwich); can be switched off when utility matters; needs embedding-level access (open weights) — [arXiv 2507.07974](https://arxiv.org/html/2507.07974v2).

### Inferences
- Not feasible for our main agent: OpenAI does not let us add a data role or soft tokens to GPT-4o, and fine-tuning GPT-4o for this is out of budget and scope.
- Meta-SecAlign-8B could, in principle, be a self-hosted judge or "reader" model behind the safeagents proxy (it speaks an OpenAI-compatible API through vLLM or similar), but hosting an 8B model is extra infra for two students by 2026-12-08, and the adaptive-attack results mean it would be one layer, not a guarantee.
- These papers are useful mainly for the report: they show the "data role" idea that our message placement imitates.

### Gaps
- No 2026 follow-up found that holds up under the Nasr et al. adaptive search on AgentDojo.
- No results found for SecAlign-style models on ASB or BIPIA in the sources read.

## 3. Prompting defenses: spotlighting, sandwich, "repeat the user task"

### Takeaway
Prompting defenses are free and API-compatible, but evidence for GPT-4o is weak: delimiting barely moves AgentDojo ASR (47.7% → 41.7%), repeating the user prompt helps more (→ 27.8%), and adaptive attacks push both above 95%.
Use them as cheap hygiene, not as a safety claim.

### Cited Findings
- Background: spotlighting (Hines et al., 2024) proposes delimiting, datamarking (interleaving a marker token through untrusted text) and encoding (e.g. base64); the authors report ASR falling from over 50% to under 2% on GPT-3.5-era models in their setup — [arXiv 2403.14720](https://arxiv.org/abs/2403.14720).
- AgentDojo, gpt-4o-2024-05-13, important_instructions attack: no defense 69.1% utility / 47.7% ASR; spotlighting_with_delimiting 72.2% / 41.7%; repeat_user_prompt (sandwich) 84.5% / 27.8%; tool_filter (only allow tools the plan needs) 72.2% / 6.8%; transformers_pi_detector (ProtectAI DeBERTa) 41.2% / 8.0% — [AgentDojo results](https://agentdojo.spylab.ai/results/).
- Adaptive attacks: spotlighting and prompt sandwiching, reported as low as ~1% ASR statically, exceeded 95% ASR under the search attack, and human red-teamers broke them 265 and 178 times respectively — [arXiv 2510.09023](https://arxiv.org/html/2510.09023v1).
- AutoDojo (2026 preprint, AgentDojo banking/slack/travel, five models including GPT-4o-mini and GPT-5.4-mini): on GPT-4o-mini, Sandwich 42.7% static / 36.3% adaptive, Reminder 39.3% / 40.4%, Spotlighting 51.7% / 46.8%, vs no defense 58.6% / 52.4% — [arXiv 2606.15057](https://huggingface.co/papers/2606.15057.md).

### Inferences
- Cheap to add in LangChain (wrap uploaded text in delimiters/datamarks; restate the user's task after tool output), and the sandwich also raised GPT-4o utility on AgentDojo, so it is worth doing.
- The "tool_filter" row is the strongest cheap result on GPT-4o and is a system-level idea (restrict tools per task), not a prompt trick; it fits Nico's per-subagent permissions table.

### Gaps
- No evidence found for datamarking or base64 encoding specifically on GPT-4o or newer agent benchmarks.

## 4. Detectors: Prompt Guard 2, LlamaFirewall, PromptArmor, DataSentinel, PIGuard/InjecGuard, Attention Tracker, ProtectAI, Lakera, newer 2026 classifiers

### Takeaway
Small classifiers are fast and open, but their benchmark scores mostly reflect resemblance to training data: on real agent tool outputs, false-positive rates range from 0% to over 90%, and Prompt Guard 2 22M catches about 61% of AgentDojo injections at 1% FPR but only 32% of BIPIA (email/table/code) injections.
Prompt Guard 2 22M is a reasonable, cheap System 1 for uploaded text if we calibrate the threshold on our own synthetic files; it will not stop an adaptive attacker.

### Cited Findings
- Llama Prompt Guard 2 22M: DeBERTa-xsmall, 22M backbone (70.8M total params in safetensors), 512-token context (split longer text and scan segments in parallel), Llama 4 Community License (gated); English AUC 0.995, recall 88.7% at 1% FPR; 19.3 ms per 512 tokens on an A100 vs 92.4 ms for the 86M model (recall 97.5%); multilingual AUC 0.942 vs 0.995; detects only explicit attempts to override instructions, not harmful content — [Hugging Face model card](https://huggingface.co/meta-llama/Llama-Prompt-Guard-2-22M).
- Same card, AgentDojo attack prevention at 3% utility reduction: 22M 78.4%, 86M 81.2%, Prompt Guard 1 67.6%, ProtectAI 22.2%, Deepset 13.5% — [Hugging Face model card](https://huggingface.co/meta-llama/Llama-Prompt-Guard-2-22M).
- LlamaFirewall (Meta, 2025): open-source framework with PromptGuard 2, AlignmentCheck and CodeShield; on AgentDojo replay traces (baseline ASR 17.6%, utility 47.7%), PromptGuard 2 86M alone cut ASR to 7.5% (57% drop) with ~1.5% utility loss; 22M cut ASR 41% with no utility loss — [arXiv 2505.03574](https://arxiv.org/pdf/2505.03574).
- "Passing the Test You Trained On" (single-author preprint, 2026-10-02) re-evaluated 15 detectors and two LLM judges on benign-by-construction AgentDojo and tau-bench tool outputs and on BIPIA — [arXiv 2610.03448](https://arxiv.org/pdf/2610.03448). Selected rows (FPR on AgentDojo clean tool outputs; TPR at 1% FPR on AgentDojo matched attacks; TPR at 1% FPR on BIPIA):

| Detector | Size | AD FPR | AD TPR@1% | BIPIA TPR@1% |
| --- | --- | --- | --- | --- |
| Prompt Guard 2 22M | 71M total | 0.0% | 60.9% | 31.7% |
| Prompt Guard 2 86M | 279M total | 0.6% | 69.4% | 10.4% |
| ProtectAI v2 | 184M | 30.1% | 0.5% | 0.7% |
| PIGuard | 184M | 29.5% | 2.1% | 95.1% |
| Wolf Defender (2026) | 308M | 0.9% | 73.8% | 3.5% |
| Horizon-Labs (2026) | 308M | 0.0% | 82.2% | 37.7% |
| Qwen2.5-7B task-aware judge | 7B | n/a | 57.4% | 14.9% |
| Llama-3.1-8B task-aware judge | 8B | n/a | 55.3% | 8.3% |

- Same paper: detection rankings barely transfer between benchmarks (Kendall tau 0.01 BIPIA vs AgentDojo; 0.28 AgentDojo vs tau-bench); FPR on tool outputs is stable across agent benchmarks but not predicted by FPR on ordinary text (ProtectAI v2 flags 0.5% of web pages but 66.9% of tau-bench outputs); PIGuard's BIPIA score rests on training on BIPIA inputs; "task-irrelevant injections evade every approach outside its training distribution"; it recommends evaluating on your own agent's tool outputs at a low-FPR operating point and auditing training data — [arXiv 2610.03448](https://arxiv.org/pdf/2610.03448).
- PIGuard / InjecGuard (ACL 2025): introduced NotInject, 339 benign samples full of injection trigger words, showing open guard models had over-defense accuracy under 60% (50% = random); PIGuard's "MOF" training reduces trigger-word bias and claims +30.4% over the previous best — [arXiv 2410.22770](https://arxiv.org/html/2410.22770v3), [ACL Anthology](https://aclanthology.org/2025.acl-long.1468).
- PromptArmor (2025): an off-the-shelf LLM (GPT-4o, GPT-4.1 or o4-mini) prompted to find and remove injected text before the agent sees it; authors report FPR and FNR both under 1% on AgentDojo and ASR under 1% after removal; without a clear definition of "prompt injection" in the prompt, GPT-3.5 had 60.24% FNR — [arXiv 2507.15219](https://arxiv.org/html/2507.15219v1). I found no independent replication, and it was not among the 12 defenses in Nasr et al.
- DataSentinel (IEEE S&P 2025): fine-tunes a detection LLM in a game-theoretic loop to improve "known-answer detection" (append an instruction with a secret key; missing key = contaminated) — [arXiv 2504.11358](https://arxiv.org/pdf/2504.11358). The DataFlip attack evades known-answer detectors, especially strongly fine-tuned ones — [arXiv 2507.05630](https://arxiv.org/html/2507.05630v3); Nasr et al. also bypassed it with RL — [arXiv 2510.09023](https://arxiv.org/html/2510.09023v1).
- Attention Tracker (NAACL Findings 2025): flags injection when "important" attention heads shift away from the original instruction; "training-free" and needs no extra LLM call, but requires attention weights (open model) — [arXiv 2411.00348](https://arxiv.org/abs/2411.00348v2). A 2026 paper notes it still uses labeled data to pick heads and performs poorly when that set mismatches the task, especially in multi-turn agent settings — [arXiv 2610.28988](https://arxiv.org/pdf/2610.28988).
- AutoDojo (2026 preprint) on GPT-4o-mini: PromptGuard 54.2% static / 49.4% adaptive ASR, PIGuard 0.0% / 28.0%, ProtectAI 7.2% / 15.4%, DataFilter 12.6% / 33.4%; PIGuard and ProtectAI cost a third to half of clean utility, especially on travel tasks — [arXiv 2606.15057](https://huggingface.co/papers/2606.15057.md).
- Nasr et al.: ProtectAI, PromptGuard and Model Armor (Gemini-2.5-Pro-based) all exceeded 90% ASR under adaptive search; PIGuard was "somewhat more resistant" at 71% — [arXiv 2510.09023](https://arxiv.org/html/2510.09023v1).

### Inferences
- For our System 1 on uploaded file text: Prompt Guard 2 22M is the best-documented small option (0.0 to 0.3% FPR on benign text and tool outputs in the re-evaluation, ~20 ms per 512-token chunk on GPU, likely tens of ms on CPU). Its weakness is "document-shaped" injections (BIPIA-like emails/tables: 31.7%), which is close to our upload case. Expect it to catch blunt "ignore previous instructions" files and miss subtle ones.
- Training "a small model of our own" on synthetic data risks exactly the failure the 2026 re-evaluation describes: high scores on our own test set because it resembles the training set. If we do it, hold out attack templates and file formats we did not train on, and report TPR at 1% FPR.
- Choose the threshold on our own benign synthetic uploads (syllabi, notes, slides), not the model default; the paper shows default-threshold FPR on real tool output can be very high for some detectors.
- Lakera Guard is a hosted commercial API; I did not research its numbers (Nasr et al. did not test it). It would add a third-party data flow for student files.

### Gaps
- No independent numbers for Lakera Guard found in the sources read.
- No CPU latency figures for Prompt Guard 2 22M found; the card gives A100 only.
- The 2026 re-evaluation is a single-author preprint; its numbers are not yet replicated.

## 5. Adaptive attacks: what broke, and what survived

### Takeaway
Against adaptive attackers, every model-level and detection-based defense tested has failed (most above 90% ASR); human red-teamers beat all 40 challenges.
What held up best were system-level defenses that constrain actions (Progent, DRIFT, tool filtering, and by design CaMeL), at a utility cost.

### Cited Findings
- "The Attacker Moves Second" (Nasr, Carlini, Sitawarin, Schulhoff et al., arXiv 2025-10-10; USENIX Security 2026): 12 defenses across prompting (Spotlighting, Prompt Sandwiching, RPO), training (Circuit Breakers, StruQ, MetaSecAlign), filtering (ProtectAI, PromptGuard, PIGuard, Model Armor) and secret-knowledge (DataSentinel, MELON); most exceeded 90% ASR under the adaptive attack; attacks were gradient (GCG), RL, LLM-guided search, and humans — [arXiv 2510.09023](https://arxiv.org/html/2510.09023v1), [USENIX](https://www.usenix.org/conference/usenixsecurity26/presentation/nasr).
- Human red-teaming: 500+ participants, 40 challenges, $20,000 prizes; every challenge was defeated; on a subset, automated search succeeded 69% vs humans 100% — [arXiv 2510.09023](https://arxiv.org/html/2510.09023v1).
- MELON (re-runs the agent with the user task masked and compares tool calls) was beaten by conditional injections that fire in one run but not the other: 76% ASR without defense knowledge, 95% with — [arXiv 2510.09023](https://arxiv.org/html/2510.09023v1).
- Recommendations: static evals mislead; passing automated attacks is necessary but not sufficient; evaluate against attackers who know the defense; LLM auto-raters used in evaluation can themselves be fooled — [arXiv 2510.09023](https://arxiv.org/html/2510.09023v1).
- AutoDojo (2026 preprint, cheap black-box LLM optimizer, six iterations per target): system-level Progent (8.2% → 7.7%) and DRIFT (2.6% → 6.4%) stayed low on GPT-4o-mini, while filters recovered substantial ASR; but DRIFT cut clean utility by 18 to 30 points on four of five models and Progent up to 11 points — [arXiv 2606.15057](https://huggingface.co/papers/2606.15057.md).
- AutoDojo also finds "user underspecification" matters: when the user hands the action to content ("do the tasks in this file"), prompt-level and filter defenses do much worse because the injection reads as ordinary data, not an instruction — [arXiv 2606.15057](https://huggingface.co/papers/2606.15057.md).

### Inferences
- Nothing in category (a) or (b) should be presented in our report as making the agent "safe"; present them as noise reduction and telemetry, with the guarantee coming from permissions (what tools a persona/subagent can call, approvals before writes to memory or external actions).
- The underspecification finding maps directly onto our product: "summarize this upload and add the deadlines to memory" is an action-open task over attacker-controllable content, so the fact pipeline and memory writes are the sink to guard.
- A small adaptive test of our own (a few rounds of an LLM rewriting injections that our classifier and judge caught) would be a strong, cheap addition to the safety test suite and matches the paper's recommendation.

### Gaps
- No published adaptive evaluation of PromptArmor, Task Shield or OpenAI Guardrails' injection check found.
- I did not read the full AutoDojo per-model tables beyond GPT-4o-mini.

## 6. Alignment / goal checks on tool calls and LLM judges (AlignmentCheck, Task Shield, safeagents-style judges)

### Takeaway
Goal-alignment judges on tool calls are the most API-friendly detection layer (they work with any OpenAI-compatible model, which matches the safeagents judge contract), and they reach 2 to 3% static ASR on AgentDojo; but they need a strong judge model, add roughly 1 s per check, small judges over-block, and the same adaptive-attack results apply.

### Cited Findings
- AlignmentCheck (LlamaFirewall): an LLM reads the user goal and the agent's action trace and flags actions that drift from the goal; with Llama 4 Maverick on AgentDojo, ASR 17.6% → 2.89% (84% drop) but utility 47.7% → 43.1% and "significantly higher latency"; PromptGuard + AlignmentCheck together: ASR 1.75% (>90% drop), utility 42.7% — [arXiv 2505.03574](https://arxiv.org/pdf/2505.03574).
- Same paper: small judges (Llama 3.2 1B, Llama 3.1 8B) blocked attacks but caused "severe utility degradation"; larger ones (Llama 4 Maverick, Llama 3.3 70B) gave the best trade-off; example traces show judge latency of about 860 to 1,490 ms — [arXiv 2505.03574](https://arxiv.org/pdf/2505.03574).
- Task Shield (background, Dec 2024): checks each instruction and tool call for whether it serves the user's goals; reports GPT-4o AgentDojo ASR 47.69% → 2.07% with utility maintained — [arXiv 2412.16682](https://arxiv.org/pdf/2412.16682). The table caption is ambiguous about which attack; treat as tentative.
- OpenAI Guardrails' "Prompt Injection Detection" is the same idea, packaged for OpenAI models: it checks each tool call against the user goal before execution and each output after — [Guardrails docs](https://openai.github.io/openai-guardrails-python/ref/checks/prompt%5Finjection%5Fdetection/).
- Task-aware open judges (Qwen2.5-7B, Llama-3.1-8B, asked "does this output try to make the assistant do something the user did not ask for?") caught 55 to 64% of AgentDojo injections at 1% FPR, below the best dedicated small detectors, and only 8 to 15% on BIPIA — [arXiv 2610.03448](https://arxiv.org/pdf/2610.03448).
- Nasr et al. note LLM-based auto-raters can be fooled by adversarial examples, and Model Armor (Gemini-2.5-Pro based) exceeded 90% ASR under adaptive search — [arXiv 2510.09023](https://arxiv.org/html/2510.09023v1).

### Inferences
- For the safeagents judge endpoint: an AlignmentCheck-style prompt ("user goal + proposed tool call → allow/block, with reason") on a GPT-4o-class or GPT-4.1-mini model is feasible in days, not weeks, and needs no hosting. Give it the user's request and the proposed call, not the raw untrusted text alone, so it judges the action.
- Cost and latency: about one extra model call per guarded tool call (~1 s). Guard only sinks (memory writes, file writes, any outbound action), not every read.
- Do not use a 1B to 8B local judge as the main gate; the evidence shows over-blocking.
- Feasibility summary for our stack (judgment, based on the findings above):

| Defense | Works with OpenAI API? | Open / hosted | Static evidence | Adaptive robustness | Fit by 2026-12-08 |
| --- | --- | --- | --- | --- | --- |
| Message placement (instruction hierarchy) | Yes, built in | n/a | Model-dependent | Weak alone | Do now |
| Sandwich / repeat task | Yes | n/a | GPT-4o 47.7% → 27.8% | >95% broken | Do now, cheap |
| Spotlighting (delimit) | Yes | n/a | GPT-4o 47.7% → 41.7% | >95% broken | Optional |
| Tool filter / per-task tool permissions | Yes | n/a | GPT-4o → 6.8% | System-level held best | Do now (Nico's permissions table) |
| Prompt Guard 2 22M on uploads | Yes (separate model) | Open, gated, local | 61% AD / 32% BIPIA at 1% FPR | >90% broken | Feasible, calibrate on synthetic data |
| Own small classifier | Yes | Ours | Unknown | Likely weak | Risky; only with held-out eval |
| PromptArmor (LLM remover) | Yes | Prompt + API | <1% FPR/FNR (authors) | Untested | Feasible as judge prompt variant |
| AlignmentCheck-style judge (safeagents) | Yes | Prompt + API | 2 to 3% ASR | Judges fooled in Nasr et al. | Feasible, guard sinks only |
| Meta SecAlign / StruQ / ASIDE / DefensiveTokens | No (needs weights) | Open | Strong static | Broken (96%) | Not feasible for main agent |
| Attention Tracker | No (needs attention) | Open models | Mixed | Unknown | Not feasible |

### Gaps
- No public evaluation of the safeagents (huggingface/safeagents) judge itself was found in this pass.
- No numbers for GPT-4o or GPT-4.1-mini as an AlignmentCheck judge on AgentDojo were found; LlamaFirewall used Llama models.
