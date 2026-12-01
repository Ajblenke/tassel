# Fewer loops and fewer agents hold up best

ACE is peer reviewed but not proven for this use.
Its gains depend on feedback a course assistant does not have.
The paper (ICLR 2026) reports large gains: AppWorld rose from **42.4 to 59.5** and finance tasks from **69.1 to 81.9**, mostly with DeepSeek-V3.1 in all three roles ([arXiv 2510.04618v3](https://arxiv.org/html/2510.04618v3)).
Those numbers are self-reported single runs on tasks with labels or execution feedback.
No independent replication was found.
Where feedback was missing, label-free online ACE scored **below doing nothing** on FiNER (67.3 against 70.7), and the authors warn that contexts "may degrade" without reliable signals ([arXiv 2510.04618v3](https://arxiv.org/html/2510.04618v3)).
A course assistant's only real signal is a student saying an answer was right or wrong.
That makes a student-approved edit the closest thing to ground truth, and it is the option Joseph already prefers.
On agent count, the evidence agrees with Joseph's concern in general, with one exception.
The largest failure study found multi-agent frameworks failing on **41% to 86.7%** of tasks, mostly through design and handoff errors ([MAST, arXiv 2503.13657](https://arxiv.org/html/2503.13657v3)).
Under equal token budgets, single agents matched or beat multi-agent systems on multi-hop reasoning ([Tran and Kiela, arXiv 2604.02460](https://arxiv.org/abs/2604.02460)).
The exception is breadth-first reading: a deep researcher fits the profile where subagents measurably help.
Roles that decide or write shared state (reviewer, chief of staff) fit the profile where they hurt.
This report lays out evidence and options; the choices belong to Joseph and Nico, and the decision questions are at the end.

Sources and depth: the research notes were gathered on 2026-11-28.
"ACE" here means Agentic Context Engineering (Zhang et al.), the playbook loop in `docs/memory-design.md` section 6.6.
It is not the Abstract-Concrete-Execute security design mentioned in the earlier injection report.
Labels used below: measured means an experiment; guidance means vendor or practitioner advice without controlled data.

## ACE's gains come from labels and execution feedback

ACE splits one model into three roles.
A Generator does the task, a Reflector extracts lessons, and a Curator writes small "delta" bullets.
Plain code, not a model, merges the bullets into an itemized playbook, which avoids the "context collapse" of full rewrites ([arXiv 2510.04618](https://arxiv.org/html/2510.04618)).
The paper passed ICLR 2026 review ([ICLR listing](https://iclr.cc/virtual/2026/10018667)), but the reviews themselves were not found.

The headline tables use labels or execution signals.

| Setting | Base | ACE | Signal ACE learned from |
| --- | --- | --- | --- |
| AppWorld, offline | 42.4 | 59.4 | Labels and code execution |
| AppWorld, online | 42.4 | 59.5 | Code execution, no labels |
| Finance average, offline | 69.1 | 81.9 | Labels |
| Finance average, online | 69.1 | 72.9 | None |
| FiNER, online | 70.7 | 67.3 | None |
| FiNER, Reflector corrupted each round | 70.7 | 66.7 | Wrong feedback |

Source for all rows: [arXiv 2510.04618v3](https://arxiv.org/html/2510.04618v3).

The pattern is clear.
ACE held up where code ran and returned errors.
It shrank or reversed where nothing checked the answer.
The authors say ACE needs "a reasonably strong Reflector" and that a weak one can make the context "noisy or harmful" ([arXiv 2510.04618v3](https://arxiv.org/html/2510.04618v3)).
With Llama-3.3-70B the paper's own gain on FiNER was only **1.1 points online and 2.4 offline** ([arXiv 2510.04618v3, Tables 7-9](https://arxiv.org/html/2510.04618v3)).
GPT-4o, the project's development model, was not tested.

Independent checks are thin.
A third-party technical review found that the stated gains over ICL and GEPA do not match the table averages without an unstated aggregation rule.
It also notes no confidence intervals over seeds or task orders, and that one model in three roles is "organization, not independent verification" ([Zhou review, 2026-09-28](https://www.zhongzhuzhou.org/blog/2026-09-28-ace-technical-review-en/)).
A later paper ran ACE on top of GRPO-trained 7B and 8B models and found it roughly on par, sometimes worse: ALFWorld Pass@1 was 66.34 against 69.46 for the trained base ([arXiv 2603.16843](https://arxiv.org/html/2603.16843)).
The baselines in the ACE paper also leave out the simplest options: retrieval of past successful runs and a human-written playbook ([arXiv 2510.04618v3](https://arxiv.org/html/2510.04618v3)).

A course assistant has no unit tests.
Questions about readings, deadlines and grading have no execution result.
Its setting is closer to the finance no-label rows than to AppWorld, and there the paper's own evidence ranges from a small gain to a loss.

## Self-written playbooks bloat, drift and copy their own mistakes

ACE trades context collapse for growth.
On the official repo, a user reproducing the finance run reported a playbook **over 100K tokens before 300 examples**, a Curator that "cannot merge or delete" bullets, and a token budget flag that was ignored ([ace-agent/ace #11](https://github.com/ace-agent/ace/issues/11)).
The paper describes merging similar bullets, but lists contradiction detection and periodic pruning only as possible extensions ([arXiv 2510.04618v3](https://arxiv.org/html/2510.04618v3)).
The Zhou review adds that similarity merging can erase exceptions, and that helpful and harmful counters are "observations, not causal credit" ([Zhou review](https://www.zhongzhuzhou.org/blog/2026-09-28-ace-technical-review-en/)).
More reflection is not always better: AppWorld peaked at 5 rounds (67.6) and fell at 10 (65.2) ([arXiv 2510.04618v3, Table 19](https://arxiv.org/html/2510.04618v3)).
Every reported run is a bounded benchmark pass; none covers months of use.

The deeper risk is that wrong lessons spread.
An ACL 2026 study found agents show "experience-following": a flawed stored record is copied into new outputs, which then feed back into memory ([Xiong et al., arXiv 2505.16067](https://arxiv.org/abs/2505.16067)).
Its fix, "selective addition" with a quality check before storing, gave about **10% absolute gain**.
MINJA planted malicious memory records through normal queries alone, with **98.2% injection success** and 76.8% attack success ([arXiv 2503.03704](https://arxiv.org/abs/2503.03704)).
"Your Agent May Misevolve" (ICLR 2026) found safety alignment decaying as self-evolving agents accumulated memory, and called the tried mitigations "far from a comprehensive solution" ([arXiv 2509.26354](https://arxiv.org/pdf/2509.26354)).
No attack paper targets ACE playbooks directly, but nothing in ACE's design blocks these channels.
Any text a student uploads or types can become a lesson.

This collides with the project's own rules.
D14 loads `AGENTS.md` as system-level authority in every call and says agents may not edit it.
Section 6.6 of `docs/memory-design.md` puts ACE bullets inside the same file.
A poisoned bullet there would carry more authority than any fact in memory.
The two need reconciling whichever option is chosen.

Cost also changes with the comparison.
ACE's reported savings (82.3% less latency than GEPA, token cost on FiNER from $17.7 to $2.9 against Dynamic Cheatsheet) are against other prompt optimizers ([arXiv 2510.04618v3](https://arxiv.org/html/2510.04618v3)).
Against a fixed `AGENTS.md`, ACE only adds calls: one generation, up to 5 reflection rounds, and one curation per task.
The Zhou review notes that evaluation input tokens rise because the playbook rides in every call ([Zhou review](https://www.zhongzhuzhou.org/blog/2026-09-28-ace-technical-review-en/)).

## A human gate captures the part of ACE that matters

ACE's own ablation shows where its gain comes from.
On AppWorld, Generator plus Curator with no Reflector and no multi-epoch training reached **55.1**, against 42.4 base and 59.4 for the full loop ([arXiv 2510.04618v3](https://arxiv.org/html/2510.04618v3)).
Most of the gain comes from writing small, itemized bullets and merging them in code.
That design fits an approval step: the Curator's output is a short bullet a student can read before code merges it.

Every automatic method with a strong result had an outcome signal.

| Method | Feedback it needs | Evidence |
| --- | --- | --- |
| Reflexion (2023) | Task success or tests | [arXiv 2303.11366](https://arxiv.org/abs/2303.11366) |
| ExpeL (AAAI 2024) | Success or failure on training tasks | [arXiv 2308.10144](https://arxiv.org/abs/2308.10144) |
| Agent Workflow Memory (ICML 2025) | Success signal or self-evaluation | +24.6% and +51.1% relative on Mind2Web and WebArena, beating human-written workflows by 7.9% ([arXiv 2409.07429](https://arxiv.org/abs/2409.07429)) |
| Dynamic Cheatsheet (2025) | None claimed | Gains on self-checkable puzzles; fell below base on finance without labels ([arXiv 2504.07952](https://arxiv.org/abs/2504.07952); [arXiv 2510.04618v3](https://arxiv.org/html/2510.04618v3)) |
| LangMem prompt optimizer | Optional score, comment or revised answer | 1 to 10 calls per update; no human-review step in the docs ([LangMem docs](https://langchain-ai.github.io/langmem/guides/optimize_memory_prompt/)) |

None was tested with only human-preference feedback, over months, or in education.

The one controlled test of static context files does not show them winning either.
"Evaluating AGENTS.md" (ICLR 2026 oral) found context files gave no gain in coding task success and raised inference cost by **over 20%**.
The authors advise human-written files that state only minimal requirements ([Gloaguen et al., arXiv 2602.11988](https://arxiv.org/abs/2602.11988)).
That study is coding only, but it argues for short persona files whichever way they are updated.

The options below are described, not ranked.

| Option | Extra model calls | Who decides what is stored | Evidence for it |
| --- | --- | --- | --- |
| No learning; student edits the class `AGENTS.md` | 0 | Student | Gloaguen et al.: keep it minimal |
| Agent proposes one bullet; student approves before code merges it | 1 per proposal | Student | Matches "selective addition"; no direct test |
| Proposals batched into one approval per session or per date (Q3) | 1 per batch | Student | No direct test |
| Retrieval over approved past Q&A, no playbook | 0 to 1 | Student, at approval | Experience-following: retrieval copies whatever is stored |
| Reflector and Curator, then student approval (section 6.6 today) | About 3 to 7 per pass | Model proposes, student approves | ACE paper, with the caveats above |
| Full ACE with no approval | About 3 to 7 per task | Model | ACE paper only |

An approval gate also leaves a provenance trail: who approved which bullet, and when.
That fits the authority rules already in `docs/memory-design.md` for fact memory.
It also treats a memory write like a tool with effects, which is Joseph's stated rule.
The open cost is attention: more prompts mean more rubber-stamping, so batching and short diffs matter.

## Multi-agent failures come mostly from design and handoffs

MAST annotated 1,600+ traces from 7 open-source multi-agent frameworks, with expert agreement at kappa 0.88 ([arXiv 2503.13657](https://arxiv.org/abs/2503.13657)).
Failure rates ranged from **41% to 86.7%**.
About 44% of failures came from system design and specification, about 32% from misalignment between agents, and about 24% from verification ([MAST v3](https://arxiv.org/html/2503.13657v3)).
The single largest modes were step repetition (15.7%), reasoning-action mismatch (13.2%) and not knowing when to stop (12.4%).
Better role specs raised ChatDev success by about 9.4%, and a high-level verification step by about **15.6%**.
The authors still call these tactical fixes "limited and inconsistent" ([MAST v3](https://arxiv.org/html/2503.13657v3)).

Kim et al. compared a single agent with four multi-agent layouts across 260 configurations, with tools, prompts and compute held equal ([arXiv 2512.08296](https://arxiv.org/abs/2512.08296)).

| Layout | Error amplification vs one agent | Turns per task | Successes per 1K tokens |
| --- | --- | --- | --- |
| Single agent | 1.0x | 7.2 | 67.7 |
| Independent | 17.2x | 11.4 | 42.4 |
| Decentralized | 7.8x | 26.1 | 23.9 |
| Centralized (orchestrator) | 4.4x | 27.7 | 21.5 |
| Hybrid | 5.1x | 44.3 | 13.6 |

Source: [arXiv 2512.08296v3](https://arxiv.org/html/2512.08296v3).

The centralized layout, which is what Deep Agents builds, contains errors best among multi-agent layouts.
The authors also report the amplification effect was not significant after controlling for other metrics (p = 0.658), so the ranking is suggestive.
The cost numbers are firmer: about **4x the turns** and a third of the successes per token.
Anthropic reports the same from production: "small changes to the lead agent can unpredictably change how subagents behave" ([Anthropic, 2025-06-13](https://www.anthropic.com/engineering/multi-agent-research-system)).

MAST studied frameworks like ChatDev and MetaGPT, not Deep Agents.
No study was found that counts failures as subagents go from 2 to 5 in an orchestrator setup.
So "more agents, more failures" is supported as a direction, not as a rate for this design.

## Subagents help on parallel reading and hurt on shared decisions

The measured results split cleanly by task shape.
Anthropic's research system beat a single agent by **90.2%** on an internal research eval, but used about **15x the tokens** of a chat; token use alone explained 80% of the variance on BrowseComp ([Anthropic, 2025-06-13](https://www.anthropic.com/engineering/multi-agent-research-system)).
Kim et al. found +80.8% on decomposable finance tasks, but every multi-agent layout hurt sequential planning, by **-39.1% to -70.0%** ([arXiv 2512.08296v3](https://arxiv.org/html/2512.08296v3)).
They also found returns turn flat or negative once a single agent already scores above about 45%.
Under equal reasoning budgets, Tran and Kiela found single agents "consistently match or outperform" multi-agent systems on multi-hop reasoning ([arXiv 2604.02460](https://arxiv.org/abs/2604.02460)).

Practitioners draw the same line.
Cognition argues for one thread because "actions carry implicit decisions," and parallel subagents make conflicting assumptions ([Cognition, 2025-06-12](https://cognition.com/blog/dont-build-multi-agents)).
LangChain says read-heavy work parallelizes well and write-heavy work does not ([LangChain, 2025-06-16](https://www.langchain.com/blog/how-and-when-to-build-multi-agent-systems)).
Anthropic and OpenAI both advise starting with one agent and adding complexity only when it measurably helps ([Anthropic, 2024-12-19](https://www.anthropic.com/engineering/building-effective-agents); [OpenAI guide](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf)).

The sources give five reasons that justify a subagent.
The Deep Agents docs list the first four: isolating a large, tool-heavy context, independent parallel work, a different model, and narrower tools or instructions ([Deep Agents docs](https://docs.langchain.com/oss/python/deepagents/subagents)).
Cognition and LangChain add a fifth: the role only reads and reports, and does not decide or write shared state.
Reading the proposed roles against that list gives the table below.
It is an inference from the sources, not a measured result for these roles.

| Role | Isolates big context | Parallel, independent | Different model | Narrower tools | Read and report only | Measured support |
| --- | --- | --- | --- | --- | --- | --- |
| Deep researcher (D15) | Yes | Yes | Maybe | Should | Yes | Anthropic, Kim et al. |
| Artist (D15) | Yes, long HTML | No | Maybe, image model | Yes, if image and template tools only | Writes a file, not shared state | None; no study compares a subagent with an image tool call |
| Reviewer | No | No | Maybe | Yes | Checks, then decides | MAST: verification +15.6%, but verifiers fail 9.1% of the time |
| Scout | Unclear | Unclear | Unclear | Read only (D6) | Yes | None found |
| Chief of staff | No | No | No | No | Decides and routes | Cognition and Kim et al. point against it |

D15 already keeps other roles waiting "until a test shows they're needed."
The evidence supports that rule, and says the test should compare with and without the role at **matched token budgets**, since unequal budgets explain much of the reported multi-agent gain.

## Every subagent is another deputy for injected text

Injection spreads between agents.
In Prompt Infection, a self-replicating injection passed from agent to agent and steered infected agents toward ones holding useful tools ([arXiv 2410.07283](https://arxiv.org/html/2410.07283v1)).
GPT-4o ignored 66% of these attacks, but the authors note a compromised GPT-4o carries out the attack more precisely.
Tagging messages from other agents cut attacks by only 5% alone; tagging plus marking untrusted data blocked all tested attacks.
That matches the project's provenance tagging, if tags survive each subagent boundary.

Orchestration adds its own path.
"MAS hijacking" reroutes which agent the orchestrator calls, a confused-deputy attack that works even when each agent alone resists injection.
With GPT-4o, a malicious local file led the system to run arbitrary code **97% of the time** ([Triedman et al., arXiv 2503.12188](https://arxiv.org/html/2503.12188v2)).
OWASP's Agentic Top 10 (2025-12-09) lists insecure inter-agent communication (ASI07) and cascading failures (ASI08) as separate risks, next to memory and context poisoning (ASI06) ([OWASP](https://genai.owasp.org/2025/12/09/owasp-top-10-for-agentic-applications-the-benchmark-for-agentic-security-in-the-age-of-autonomous-ai/)).

Deep Agents defaults widen this surface.
Subagents inherit the parent's tools, model and permissions unless `tools` or `permissions` is set, and a `general-purpose` subagent is added automatically unless replaced or disabled ([Deep Agents docs](https://docs.langchain.com/oss/python/deepagents/subagents)).
Custom subagents also do not inherit the parent's custom middleware.
If the firewall or the persona runs as middleware, each subagent needs it attached on purpose; D16 already does this for the artist's persona.
Most propagation studies use peer-to-peer or broadcast messaging.
No measured result was found for strict hub-and-spoke, where subagents never talk to each other, so the risk for this design is likely lower but unmeasured.

## Audit cost grows with handoffs, not only with agents

Every source that discusses it says multi-agent runs are harder to debug.
Anthropic needed full production tracing, outcome-based evals with an LLM judge, and about 20 starting queries; human testers still caught failures the judge missed ([Anthropic, 2025-06-13](https://www.anthropic.com/engineering/multi-agent-research-system)).
MAST needed expert annotators and an LLM judge just to find where in a trace a failure began ([arXiv 2503.13657](https://arxiv.org/abs/2503.13657)).
Turns per task rising from 7.2 to 26 to 44 in Kim et al. means roughly **4x to 6x more steps** to read per audited trace ([arXiv 2512.08296v3](https://arxiv.org/html/2512.08296v3)).

Deep Agents helps with the tooling.
It tags each subagent run with `lc_agent_name`, links it to the spawning `task` call, and with a checkpointer lets a client load the subagent's own history (needs `deepagents>=0.7.33`) ([Deep Agents docs](https://docs.langchain.com/oss/python/deepagents/subagents)).
It does not help with evaluation.
The parent sees only the subagent's final message, so each boundary needs its own prompt, tool list, permission set, test cases and judge criteria.
No study measures review time as a function of agent count, so the size of the audit cost is an estimate.

## Conclusion

The two questions turn out to be one.
Both ACE and extra agents add model calls whose output feeds another model without a check in between.
The evidence favors each only where something outside the model checks that output: execution results for ACE, a verifier or a strict reading task for subagents.
For a course assistant, the student is usually the only outside check.
That puts the approval gate, not the loop or the agent count, at the center of reliability.

The research gap is also an opening for the project.
No study tests a student-approved playbook against an automatic one, and none tests any of these methods in education.
A small synthetic-class eval could measure that: no learning, approval-gated bullets, and the section 6.6 loop, plus the main agent with and without each subagent at matched budgets.
That result would be new, and it would settle the decisions below with the project's own numbers.

## Decision questions for Joseph and Nico

| # | Question | Options from the evidence | Who |
| --- | --- | --- | --- |
| 1 | Does the persona learn at all before 2026-12-08? | No learning, student edits only; approval-gated bullets; the section 6.6 Reflector and Curator loop with approval | Both |
| 2 | If it learns, what signal does it learn from? | Explicit student thumbs or corrections; a student-revised answer (LangMem style); model self-judgement, which the ACE no-label rows warn against | Both |
| 3 | How do D14 (agents may not edit `AGENTS.md`) and section 6.6 (ACE bullets live in `AGENTS.md`) fit together? | Move the playbook to a separate file with lower authority than the persona; keep it in `AGENTS.md` but write it only through the approval merge; drop the playbook | Both |
| 4 | Is every memory write, including playbook bullets, gated like a tool with effects? | Yes, one approval per write; yes, batched per session or per date (Q3); facts gated, playbook not | Joseph, with Nico for the runtime hook |
| 5 | Can upload-derived text ever become a playbook bullet? | Never; only from tier 1 sources; only after approval with the source shown | Joseph |
| 6 | What caps the playbook's size, and who prunes it? | Fixed bullet or token cap in code; student deletes from the webapp; periodic review at set dates | Joseph |
| 7 | Which roles beyond D15 are added, and what test admits each? | None until a test shows need (D15); add a reviewer as a verification step; add others only if they pass the five-reason checklist | Nico |
| 8 | How is "a test shows it's needed" run? | Same synthetic-class eval with and without the role at matched token budgets; or a qualitative trace review | Nico, with Joseph for the eval set |
| 9 | Does each subagent get an explicit tool and permission list, and is the automatic `general-purpose` subagent disabled? | Explicit lists for all; inherit by default; explicit only for roles that read uploads | Nico |
| 10 | Does every subagent run the firewall and provenance middleware? | Attach to all by code, as D16 does for the persona; only to roles that read untrusted text | Nico, with Joseph |
| 11 | Does the artist need to be a subagent, or can it be a tool call from the main agent? | Subagent (D15, keeps long HTML out of the main chat); a tool that renders templates; decide after a small test | Nico |
| 12 | What does the initial audit cover? | Every boundary's prompt, tools, permissions and tests; main agent only, with subagents traced but unaudited; a fixed set of about 20 traces reviewed by hand | Both |
| 13 | Which model plays the Reflector and Curator, if used? | GPT-4o-class for cost, untested in the ACE paper; a stronger model for that role only; none | Nico |
