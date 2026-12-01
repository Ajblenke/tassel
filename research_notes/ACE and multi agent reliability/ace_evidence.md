# ACE (Agentic Context Engineering) and self-updating playbooks: evidence and risks

Research date: 2026-11-28.
Scope: ACE (Zhang et al., arXiv 2510.04618) and comparable self-updating context or memory methods, judged for a per-class course assistant.
This file separates what the ACE paper claims from independent evidence, and does not recommend a decision.

## What did ACE measure, against what, with what gains and models? Was it reviewed or replicated?

### Takeaway
ACE is a peer-reviewed ICLR 2026 paper with large reported gains on AppWorld (agent tasks) and two finance extraction tasks, mostly with DeepSeek-V3.1 playing all three roles.
The gains are the authors' own; I found no independent replication of the headline numbers, one detailed third-party critique, and a few later papers that use ACE as a baseline with mixed results.

### Cited Findings

**The paper and its status**
- Authors are Qizheng Zhang and 12 others; v1 2025-10-06, v2 2026-01-29, v3 2026-03-29; arXiv comment "ICLR 2026; 32 pages" — [arXiv 2510.04618](https://arxiv.org/abs/2510.04618)
- Listed in the ICLR 2026 virtual conference, so it passed peer review — [ICLR 2026 listing](https://iclr.cc/virtual/2026/10018667)
- Most authors are at SambaNova Systems; others at Stanford (incl. James Zou, Kunle Olukotun) and UC Berkeley — [arXiv HTML v3](https://arxiv.org/html/2510.04618v3)
- I could not locate the OpenReview reviews themselves; searches returned only the ICLR listing — [search result: ICLR listing](https://iclr.cc/virtual/2026/10018667)
- Design: a Generator produces trajectories, a Reflector extracts lessons, a Curator writes small "delta" bullets that are merged into an itemized playbook by deterministic (non-LLM) logic, to avoid "context collapse" from full rewrites — [arXiv HTML v3](https://arxiv.org/html/2510.04618)
- ACE builds on Dynamic Cheatsheet (DC); James Zou is an author on both — [arXiv HTML v3](https://arxiv.org/html/2510.04618v3); [Dynamic Cheatsheet, arXiv 2504.07952](https://arxiv.org/abs/2504.07952)

**Models**
- Generator, Reflector and Curator all use the same model, DeepSeek-V3.1 (671B, non-thinking mode); GPT-OSS-120B, GPT-5.1 and Llama-3.3-70B-Instruct appear in the appendix — [arXiv HTML v3](https://arxiv.org/html/2510.04618v3)
- The paper does not test GPT-4o, the project's development model — [arXiv HTML v3](https://arxiv.org/html/2510.04618v3) (absence inferred from the model list above)

**Benchmarks and baselines**
- Main benchmarks: AppWorld (test-normal, test-challenge; TGC and SGC metrics), FiNER and Formula (finance, accuracy); appendix adds DDXPlus (medical) and BIRD-SQL — [arXiv HTML v3](https://arxiv.org/html/2510.04618v3)
- Baselines: ReAct, ICL, MIPROv2, GEPA, Dynamic Cheatsheet (cumulative mode) — [arXiv HTML v3](https://arxiv.org/html/2510.04618v3)
- Notably absent baselines: plain retrieval (RAG over past trajectories), a human-written playbook, Reflexion, ExpeL, AWM — [arXiv HTML v3](https://arxiv.org/html/2510.04618v3) (from baseline list)

**AppWorld results (DeepSeek-V3.1, average of TGC/SGC across splits)**

| Method | GT labels | Average |
| --- | --- | --- |
| ReAct (base) | n/a | 42.4 |
| ReAct + ICL (offline) | yes | 46.0 |
| ReAct + GEPA (offline) | yes | 46.4 |
| ReAct + ACE (offline) | yes | 59.4 |
| ReAct + ACE (offline) | no | 57.2 |
| ReAct + DC (online) | no | 51.9 |
| ReAct + ACE (online) | no | 59.5 |

Source: [arXiv HTML v3](https://arxiv.org/html/2510.04618v3)

**Finance results (DeepSeek-V3.1)**

| Method | GT labels | FiNER | Formula | Average |
| --- | --- | --- | --- | --- |
| Base LLM | n/a | 70.7 | 67.5 | 69.1 |
| GEPA (offline) | yes | 73.5 | 71.5 | 72.5 |
| ACE (offline) | yes | 78.3 | 85.5 | 81.9 |
| ACE (offline) | no | 71.1 | 83.0 | 77.1 |
| DC (online) | no | 68.3 | 62.5 | 65.4 |
| ACE (online) | yes | 76.7 | 76.5 | 76.6 |
| ACE (online) | no | 67.3 | 78.5 | 72.9 |

Source: [arXiv HTML v3](https://arxiv.org/html/2510.04618v3)

- Abstract headline: "+10.6% on agents and +8.6% on finance"; ACE "matches the top-ranked production-level agent" on the AppWorld leaderboard average and beats it on test-challenge, with a smaller open-source model — [arXiv 2510.04618](https://arxiv.org/abs/2510.04618)
- Other models on finance (average): GPT-OSS-120B base 69.1 to 81.2 (offline, GT); GPT-5.1 base 73.3 to 82.8 (offline, GT) and 77.1 (online); Llama-3.3-70B FiNER 62.5 to 64.9 (offline, GT), only +1.1 online — [arXiv HTML v3, Tables 7-9](https://arxiv.org/html/2510.04618v3)
- DDXPlus: base 75.2, GEPA 76.4, ACE 90.2; BIRD-SQL: base 47.8, GEPA 52.2, ACE 52.9, with GEPA better on the Moderate and Challenging subsets — [arXiv HTML v3, Tables 10-11](https://arxiv.org/html/2510.04618v3)

**Independent critique**
- A third-party technical review (Zhongzhu Zhou, blog, 2026-09-28) says the paper's stated gains over ICL and GEPA do not match the table averages without an unstated aggregation rule — [Zhou review](https://www.zhongzhuzhou.org/blog/2026-09-28-ace-technical-review-en/)
- Same review: the AppWorld leaderboard comparison (IBM CUGA) is "not a controlled baseline", as the authors themselves caution — [Zhou review](https://www.zhongzhuzhou.org/blog/2026-09-28-ace-technical-review-en/)
- Same review: no confidence intervals over seeds or task orders; ablations are nested, not factorial; reflection rounds are non-monotonic — [Zhou review](https://www.zhongzhuzhou.org/blog/2026-09-28-ace-technical-review-en/)
- Same review: using one model for all three roles means "role separation is organization, not independent verification" — [Zhou review](https://www.zhongzhuzhou.org/blog/2026-09-28-ace-technical-review-en/)
- Same review: none of the benchmarks measures "indefinite, unattended self-improvement"; BIRD scoring uses an LLM judge — [Zhou review](https://www.zhongzhuzhou.org/blog/2026-09-28-ace-technical-review-en/)
- A community code review rates the AppWorld result as only partly verifiable from released code because it needs separate setup and proprietary API access; default model in code is DeepSeek-V3.1 for all roles — [ACE survey page (community)](https://hungchun0201.github.io/agentic-ai-survey/papers/ace/index.html)

**Later papers that ran ACE**
- Counterfactual Distillation (arXiv 2603.16843) ran ACE on top of GRPO-trained Qwen2.5-7B and Llama3.1-8B: ACE was roughly on par with the GRPO base, sometimes worse (ALFWorld Qwen Pass@1 66.34 vs 69.46 for GRPO; Llama 70.32 vs 72.50), sometimes better (Sokoban Qwen 61.30 vs 58.15) — [arXiv 2603.16843](https://arxiv.org/html/2603.16843)
- The same paper said ACE did not directly apply to code-execution feedback (CodeContests) without a different implementation — [arXiv 2603.16843](https://arxiv.org/html/2603.16843)
- A search summary of that paper reports the authors capped the playbook at 100 entries because the implementation only appends; I did not verify this in the full text — [arXiv 2603.16843 (PDF)](https://arxiv.org/pdf/2603.16843)
- Test-Time Self-Play (arXiv 2611.07367) used ACE as a context-optimization baseline and chose it over GEPA as the stronger variant in its preliminary runs (from search summary, not read in full) — [arXiv 2611.07367](https://arxiv.org/pdf/2611.07367)

### Inferences
- "Peer reviewed" is true, but the strongest numbers are single-run, self-reported, with one base model, on benchmarks with crisp success signals.
- The gain over the original base agent is large on AppWorld (42.4 to about 59), but the comparison set omits the simplest alternatives (retrieval of past successful trajectories, a human-written playbook).
- With small open models (7B-8B) the benefit in an independent paper was close to zero, and with Llama-3.3-70B the paper's own gain was 1 to 2 points; ACE seems to depend on a strong Reflector model.

### Gaps
- OpenReview reviewer comments and scores for ACE were not found.
- No independent replication of the AppWorld or FiNER headline numbers was found.
- No ACE results with GPT-4o or any model in the project's cost tier, other than GPT-OSS-120B.

## Does ACE depend on ground-truth labels or execution signals? What happens without labels?

### Takeaway
Yes, substantially.
Without ground-truth labels ACE still had execution feedback on AppWorld (code runs, errors), and there it held up; on finance tasks with no execution signal, label-free online ACE lost accuracy on FiNER versus doing nothing, and the authors say ACE can degrade without reliable feedback.

### Cited Findings
- The abstract says ACE adapts "without labeled supervision", using "natural execution feedback" — [arXiv 2510.04618](https://arxiv.org/abs/2510.04618)
- Authors: without ground-truth labels or reliable execution signals, "both ACE and DC may degrade in performance", and contexts can be polluted by spurious signals — [arXiv HTML v3](https://arxiv.org/html/2510.04618v3)
- Authors' limitation: ACE relies on a reasonably strong Reflector; if it cannot extract meaningful insights the context may become noisy or harmful — [arXiv HTML v3](https://arxiv.org/html/2510.04618v3)
- FiNER with no labels, online: ACE 67.3 vs base 70.7 (a 3.4-point loss); offline no-GT 71.1, barely above base; Formula no-GT stayed high (83.0 offline) — [arXiv HTML v3](https://arxiv.org/html/2510.04618v3); point also made in [Zhou review](https://www.zhongzhuzhou.org/blog/2026-09-28-ace-technical-review-en/)
- Dynamic Cheatsheet without labels fell below base on finance (65.4 vs 69.1 average) and on GPT-OSS-120B (60.9 vs 69.1) — [arXiv HTML v3](https://arxiv.org/html/2510.04618v3)
- Corrupted-reflection stress test: when the Reflector's feedback is corrupted every iteration, FiNER drops to 66.7, below base 70.7 — [arXiv HTML v3](https://arxiv.org/html/2510.04618v3)
- A GitHub issue on the official repo asks whether training and evaluation data necessarily require ground truth (issue #35; body not read) — [ace-agent/ace issues](https://github.com/ace-agent/ace/issues)
- Independent study of agent memory (Xiong et al., ACL 2026): agents show "experience-following"; flawed stored records are replicated and amplified, then fed back into memory; quality-checked "selective addition" and evaluator feedback gave about 10% absolute gain — [arXiv 2505.16067](https://arxiv.org/abs/2505.16067); [ACL Anthology](https://aclanthology.org/2026.acl-long.27/)
- Dynamic Cheatsheet also claims gains without labels (Game of 24 with GPT-4o from 10% to 99%), but the shown tasks are math and puzzles where the model can self-check — [arXiv 2504.07952](https://arxiv.org/abs/2504.07952)

### Inferences
- A course assistant answering questions about readings, deadlines and assignments has no unit tests or execution results; its feedback would be student reactions or self-judgement, closer to the finance no-label setting than to AppWorld.
- In that setting the paper's own evidence ranges from a small gain to a loss, depending on the task.
- The firewall goal (no false facts) collides with the documented failure mode: a wrong lesson stored once is reused and amplified.

### Gaps
- The exact signal the AppWorld "no GT" setting uses (API errors only, or also task-completion hints) was not confirmed in the text I read.
- No study found of ACE-style playbooks with human-preference or thumbs-up feedback only.

## Known failure modes: context collapse, playbook bloat, drift, poisoned bullets, cost

### Takeaway
ACE is designed against context collapse, but it trades that for bloat: the official code appends only, and a user reproducing the finance run reported a playbook over 100K tokens.
Separate 2025-2026 work shows that self-written agent memory can be poisoned through normal queries and can erode safety behaviour over time.

### Cited Findings

**Context collapse (the problem ACE targets)**
- Iterative full rewrites shrink context; a cited example went from 18,282 tokens (66.7% accuracy) to 122 tokens (57.1%) in one step — [ACE paper, via search summary](https://arxiv.org/html/2510.04618v1)

**Bloat and growth**
- GitHub issue #11 (2026-01-19): reproducing the finance offline run, the playbook passed 100K tokens before 300 examples, hit rate limits, the curator "cannot merge or delete" bullets, and `--playbook_token_budget` was ignored; no maintainer reply was visible — [ace-agent/ace #11](https://github.com/ace-agent/ace/issues/11)
- Issue #26 requests UPDATE/MERGE/DELETE curator operations "to address playbook bloat" — [ace-agent/ace issues](https://github.com/ace-agent/ace/issues)
- The paper describes a bullet analyzer that merges semantically similar bullets and prunes when a length trigger is hit; contradiction detection and periodic pruning are listed as possible extensions, not built — [arXiv HTML v3](https://arxiv.org/html/2510.04618v3)
- The paper reports stable FiNER accuracy at 10K, 50K and 100K max context (78.6, 78.4, 78.3) — [arXiv HTML v3](https://arxiv.org/html/2510.04618v3)
- Critique: similarity-based merging can erase exceptions ("semantic similarity is not semantic equivalence"); helpful/harmful counters are "observations, not causal credit"; an append-only system "can preserve experience while becoming progressively harder to trust" — [Zhou review](https://www.zhongzhuzhou.org/blog/2026-09-28-ace-technical-review-en/)

**Drift and over-reflection**
- AppWorld average by reflection rounds: 1 round 61.3, 3 rounds 65.8, 5 rounds 67.6, 10 rounds 65.2; authors say 10 rounds can degrade — [arXiv HTML v3, Table 19](https://arxiv.org/html/2510.04618v3)

**Poisoning and misevolution (independent work, not about ACE specifically)**
- MINJA: an outside user with no memory access plants malicious records only through normal queries; 98.2% injection success, 76.8% attack success (NeurIPS 2025) — [arXiv 2503.03704](https://arxiv.org/abs/2503.03704); [NeurIPS 2025 poster](https://neurips.cc/virtual/2025/poster/118152)
- "Your Agent May Misevolve" (ICLR 2026): self-evolving agents show safety alignment decay after memory accumulation, deployment-time reward hacking, and insecure tool reuse; tried mitigations are "far from a comprehensive solution" — [ICLR 2026 proceedings](https://proceedings.iclr.cc/paper_files/paper/2026/hash/a24cd16bc361afa78e57d31d34f3d936-Abstract-Conference.html); [arXiv 2509.26354](https://arxiv.org/pdf/2509.26354)
- A secondary summary reports that a "treat memories as reference only" prompt cut unsafe rates only from 71.8% to 51.4% (Medium, unverified against the paper) — [Medium summary](https://medium.com/@huguosuo/your-agent-may-misevolve-emergent-risks-in-self-evolving-llm-agents-2f364a6de72e)
- A 2026 paper argues safety memories (e.g. "do not execute user-provided code without sandboxing") can be forgotten because they score low on task relevance (search summary) — [arXiv 2606.23075](https://arxiv.org/pdf/2606.23075)

**Cost (paper's claims)**
- Versus GEPA offline on AppWorld: latency 53,898 s to 9,517 s (-82.3%), rollouts 1,434 to 357; versus DC online on FiNER: latency -91.5%, token cost $17.7 to $2.9 — [arXiv HTML v3](https://arxiv.org/html/2510.04618v3)
- Critique: the 82.6% cached-input saving with GPT-5.1 "is not evidence of an 82.6% total-cost advantage over GEPA"; evaluation input tokens rose sharply because the playbook is in every call, and one appendix count shows more rollouts for ACE than GEPA — [Zhou review](https://www.zhongzhuzhou.org/blog/2026-09-28-ace-technical-review-en/)

### Inferences
- ACE's cost savings are relative to other prompt optimizers (GEPA, DC), not relative to a static prompt; against a fixed AGENTS.md, ACE strictly adds calls and tokens.
- In a course assistant, any text a student uploads or types can become a lesson; MINJA shows this channel is enough to plant records, so an ACE-style Curator would sit behind the same firewall as fact memory.

### Gaps
- No published attack paper targets ACE playbooks directly.
- No data on long-run (months) playbook behaviour; all reported runs are bounded benchmark passes.

## How many model calls or agents does ACE add? Does a single agent with retrieval or a static AGENTS.md do as well?

### Takeaway
ACE adds a Reflector (up to 5 refinement rounds) and a Curator per task, and offline runs up to 5 epochs; it is one model in three roles, not three independent agents.
No paper compared ACE to plain retrieval or a human-written playbook; the nearest independent evidence (on AGENTS.md files in coding) finds static context files give no gain and add cost.

### Cited Findings
- Per task: Generator, then Reflector with up to 5 refinement rounds, then Curator; batch size 1; offline up to 5 epochs — [arXiv HTML v3](https://arxiv.org/html/2510.04618v3)
- So one task can cost 1 generation + up to 5 reflection calls + 1 curation call (my count from the hyperparameters; the paper does not state calls per step) — [arXiv HTML v3](https://arxiv.org/html/2510.04618v3)
- Ablation (AppWorld offline, GT): no Reflector and no multi-epoch 55.1; no multi-epoch 56.8; full 59.4 — so a Generator plus Curator alone already gets most of the gain over base 42.4 — [arXiv HTML v3](https://arxiv.org/html/2510.04618v3)
- Online ACE without an offline warm-up: 56.1 vs 59.5 with warm-up — [arXiv HTML v3](https://arxiv.org/html/2510.04618v3)
- Authors note tasks that need only concise instructions (HotPotQA, Game of 24) gain little from long contexts — [arXiv HTML v3](https://arxiv.org/html/2510.04618v3)
- "Evaluating AGENTS.md" (Gloaguen et al., ETH, ICLR 2026 oral): across several coding agents and LLMs, context files gave no improvement in task success and raised inference cost by over 20%; v1 said they tended to reduce success; agents explored more, and the authors advise human-written files describe only minimal requirements — [arXiv 2602.11988](https://arxiv.org/abs/2602.11988); [ICLR 2026](https://iclr.cc/virtual/2026/10018749)
- That study included both LLM-generated files (SWE-bench) and developer-written files (AGENTbench, 138 issues across 12 repos, per a secondary summary) — [arXiv 2602.11988](https://arxiv.org/html/2602.11988)
- Agent Workflow Memory (ICML 2025): inducing reusable workflows from past runs gave 24.6% and 51.1% relative success gains on Mind2Web and WebArena, and beat a method using human-written workflows by 7.9% — [arXiv 2409.07429](https://arxiv.org/abs/2409.07429); [ICML 2025](https://proceedings.mlr.press/v267/wang25bx.html)

### Inferences
- The "extra agents" are really extra calls of the same model with different prompts; in a Deep Agents design they could be a post-task step rather than subagents, but they still cost calls and still write to memory.
- The AGENTS.md result is coding-only, but it is the only controlled test I found of static context files, and it does not show static files winning; it shows they mostly do not help and should be short.
- AWM is the one piece of evidence that learned workflows can beat human-written ones, again on web tasks with success signals.

### Gaps
- No head-to-head of ACE vs retrieval of past successful trajectories, or vs a curated human playbook.
- No evidence on course-assistant or tutoring tasks for any of these methods.

## Comparable approaches and simpler alternatives for "the persona improves over the semester"

### Takeaway
All the automatic methods (Reflexion, ExpeL, AWM, Dynamic Cheatsheet, ACE, LangMem prompt optimization) show gains on tasks with checkable outcomes; none I found was tested with only human-preference feedback, over months, or in education.
Human-gated options (student-approved edits, periodic review, no learning) have no benchmark evidence for or against, but match the mitigation that independent memory papers recommend: check quality before anything is stored.

### Cited Findings

| Approach | What it stores | Feedback it needs | Evidence (source) |
| --- | --- | --- | --- |
| Reflexion (2023) | Verbal self-reflections per episode | Task success signal or tests | [arXiv 2303.11366](https://arxiv.org/abs/2303.11366) |
| ExpeL (AAAI 2024) | Insights extracted from successful and failed trajectories | Success/failure on training tasks | [arXiv 2308.10144](https://arxiv.org/abs/2308.10144) |
| Agent Workflow Memory (ICML 2025) | Reusable workflows | Success signal (or model self-evaluation) | +24.6% / +51.1% relative on Mind2Web / WebArena ([arXiv 2409.07429](https://arxiv.org/abs/2409.07429)) |
| Dynamic Cheatsheet (2025) | Rewritten cheatsheet | None claimed | Game of 24 GPT-4o 10% to 99%, GPQA-Diamond +9% Claude; arXiv only, no venue listed ([arXiv 2504.07952](https://arxiv.org/abs/2504.07952)); fell below base on finance without labels in ACE paper ([arXiv HTML v3](https://arxiv.org/html/2510.04618v3)) |
| ACE (ICLR 2026) | Itemized delta bullets | Labels or execution feedback work best | See sections above |
| LangMem prompt optimizer | Rewritten system prompt | Optional score, comment or revised answer per conversation | 1 call (`prompt_memory`) to 2-10 calls (`gradient`); docs mention no human-review step ([LangMem docs](https://langchain-ai.github.io/langmem/guides/optimize_memory_prompt/)) |

- Xiong et al. recommend "selective addition": quality-check task-output pairs before storing them; evaluator feedback reduced error propagation — [arXiv 2505.16067](https://arxiv.org/abs/2505.16067)
- Gloaguen et al. recommend human-written context files that state only minimal requirements — [arXiv 2602.11988](https://arxiv.org/abs/2602.11988)
- The ACE paper's own deterministic-merge design (the model proposes a delta; code applies it) is compatible with an approval step in between, since the Curator's output is a small, reviewable bullet — [arXiv HTML v3](https://arxiv.org/html/2510.04618)
- LangMem accepts a `{"revised": ...}` feedback form, i.e. a human-corrected answer, as the learning signal — [LangMem docs](https://langchain-ai.github.io/langmem/guides/optimize_memory_prompt/)

Simpler options the owners could weigh (described, not ranked):

| Option | Extra model calls | Who decides what is stored | Evidence |
| --- | --- | --- | --- |
| No automatic learning; human-edited class `AGENTS.md` | 0 | Students or owners | Only the coding-agent study above; says keep files minimal |
| Agent proposes an edit; student approves before it is saved | 1 per proposal | Student | None found; matches "selective addition" |
| Periodic batch review (e.g. at set dates) of proposed bullets | 1 per batch, plus human time | Owners or student | None found |
| Retrieval over past approved Q&A only (no playbook) | 0 to 1 (embedding) | Approval of what enters the store | Experience-following study shows retrieval copies whatever is stored, good or bad |
| Full ACE loop | About 3 to 7 per task | Model | Sections above |

### Inferences
- Every method with a strong result had an outcome signal; a course assistant's main signal is a student saying an answer was good or wrong, which is the human-approval option under another name.
- An approval gate also keeps a provenance trail (who approved which bullet, when), which fits the project's existing authority rules for fact memory.

### Gaps
- No study found that measures student-approved or human-curated memory against automatic memory.
- ExpeL and Reflexion numbers were not re-checked in this pass; the table states only their design and feedback needs.
- No Claude or Codex vendor evaluation of self-edited memory files (e.g. CLAUDE.md auto-memory) was found in this pass.
