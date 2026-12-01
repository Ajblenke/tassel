# Multi-agent vs single-agent reliability, failure points, security and auditability (2024 to 2026)

Scope: evidence for the project's architecture discussion (one main agent plus a deep researcher and an artist on LangChain Deep Agents, with scout, reviewer and chief of staff floated).
This file gives evidence only; the agent architecture is Nico's decision.
Researched 2026-11-28.
Labels used below: **[measured]** = experiment or benchmark result; **[opinion]** = engineering blog or guidance without controlled data; **[background]** = before 2025.

## Q1. How and how often do multi-agent systems fail? (MAST and similar studies)

### Takeaway
The largest failure study (MAST, 2025) found multi-agent frameworks failing on 41% to 86.7% of tasks, with most failures coming from system design and inter-agent misalignment rather than from the base model, and prompt or topology fixes recovered only part of the gap.
A 2025-2026 scaling study measured error amplification up to 17.2x for independent agents versus a single agent, falling to 4.4x when a central agent verifies.

### Cited Findings
- **[measured]** "Why Do Multi-Agent LLM Systems Fail?" (Cemri, Pan, Yang, ... Zaharia, Gonzalez, Stoica; UC Berkeley) was first posted 2025-03-17 and revised 2025-10-26 (v3); it annotates 1,600+ traces from 7 open-source multi-agent frameworks — [arXiv 2503.13657](https://arxiv.org/abs/2503.13657)
- **[measured]** Expert annotators agreed at Cohen's kappa 0.88 on 150 traces; an LLM-as-judge annotator was then used to scale labeling — [arXiv 2503.13657](https://arxiv.org/abs/2503.13657)
- **[measured]** Failure rates across the seven frameworks ranged from 41% to 86.7% — [MAST v3 HTML](https://arxiv.org/html/2503.13657v3)
- **[measured]** MAST has 14 failure modes in 3 categories. Shares of all failures (per-mode figures from the paper; category totals summed by me from the mode values): — [MAST v3 HTML](https://arxiv.org/html/2503.13657v3)
  - FC1 System design / specification, about 44%: disobey task spec 11.8%, disobey role spec 1.5%, step repetition 15.7%, loss of conversation history 2.8%, unaware of termination conditions 12.4%.
  - FC2 Inter-agent misalignment, about 32%: conversation reset 2.2%, fail to ask for clarification 6.8%, task derailment 7.4%, information withholding 0.85%, ignored other agent's input 1.9%, reasoning-action mismatch 13.2%.
  - FC3 Task verification, about 24%: premature termination 6.2%, no or incomplete verification 8.2%, incorrect verification 9.1%.
- **[measured]** Framework profiles differ: MetaGPT had 60% to 68% fewer FC1 and FC2 failures than ChatDev but 1.56x more verification (FC3) failures; HyperAgent was dominated by step repetition and incorrect verification; AppWorld's star topology showed frequent premature termination — [MAST v3 HTML](https://arxiv.org/html/2503.13657v3)
- **[measured]** Interventions on ChatDev: better role specification and giving the CEO agent the final say raised task success by about 9.4%; adding a high-level verification step gave the largest gain, about 15.6% on ProgramDev — [MAST v3 HTML](https://arxiv.org/html/2503.13657v3)
- **[measured / author conclusion]** The authors state tactical fixes (prompts, topology, conversation management) give "limited and inconsistent" improvements, "not all failure modes are resolved, and task completion rates still remain low," and argue for structural redesign and multi-level verification instead of only a final check — [MAST v3 HTML](https://arxiv.org/html/2503.13657v3)
- **[measured]** "Towards a Science of Scaling Agent Systems" (Kim et al., 20 authors; v1 2025-12-09, v3 2026-04-08) compares a single agent with four multi-agent architectures (independent, centralized, decentralized, hybrid) over 260 configurations, 6 benchmarks and 3 model families, with tools, prompts and compute standardized — [arXiv 2512.08296](https://arxiv.org/abs/2512.08296)
- **[measured]** Trace-level error amplification relative to a single agent (1.0x): independent 17.2x, decentralized 7.8x, hybrid 5.1x, centralized 4.4x; the authors say centralized verification "contains" amplification, but also report the effect was not statistically significant after controlling for other metrics (p = 0.658) — [arXiv 2512.08296v3 HTML](https://arxiv.org/html/2512.08296v3)
- **[measured]** Coordination cost in the same study: mean turns per task were 7.2 for a single agent vs 11.4 (independent), 26.1 (decentralized), 27.7 (centralized), 44.3 (hybrid); success per 1K tokens was 67.7 single-agent vs 42.4, 23.9, 21.5 and 13.6 — [arXiv 2512.08296v3 HTML](https://arxiv.org/html/2512.08296v3)
- **[measured]** Anthropic reports errors compound in long-running stateful agents, synchronous subagents create bottlenecks (the lead cannot steer them mid-task, one slow subagent blocks the run), and "small changes to the lead agent can unpredictably change how subagents behave" — [Anthropic, 2025-06-13](https://www.anthropic.com/engineering/multi-agent-research-system)

### Inferences
- MAST's largest category is specification and system design, which maps onto the owner's concern: each extra agent adds a role spec, a termination condition and a handoff that can each be wrong.
- Verification failures (about 24%) and the size of the verification intervention gain (+15.6%) suggest that if extra roles are added, a checker role is the one with measured upside; however, MAST also shows verifiers themselves fail (incorrect verification 9.1%).
- Each subagent boundary in Deep Agents returns only a final message to the parent, so FC2 modes like information withholding and ignored input have a natural place to occur at each boundary.

### Gaps
- Per-framework failure rates are in MAST figures that did not render as text; I could not confirm which framework had 41% and which 86.7%.
- MAST studies open-source research frameworks (ChatDev, MetaGPT, AG2, etc.), not LangChain Deep Agents; no failure study specific to Deep Agents' subagent pattern was found.
- No study found counts failure rate as a function of the number of agents (e.g., 2 vs 3 vs 5 subagents) in an orchestrator-subagent setup.

## Q2. Single agent vs multi-agent on the same tasks: when does adding agents help or hurt?

### Takeaway
Measured results converge: multi-agent helps on parallel, breadth-first, read-heavy tasks (Anthropic +90.2% on research; Kim et al. up to +80.8% on decomposable finance tasks) but hurts on sequential or tightly coupled tasks (down to -70% on planning), and much of the reported gain disappears when token budgets are matched.
Practitioner posts (Cognition, LangChain) agree on the split: parallel reading is fine, parallel writing or decision-making is risky.

### Cited Findings
- **[measured, internal eval]** Anthropic's multi-agent research system (Claude Opus 4 lead with Claude Sonnet 4 subagents) beat single-agent Opus 4 by 90.2% on Anthropic's internal research eval — [Anthropic, 2025-06-13](https://www.anthropic.com/engineering/multi-agent-research-system)
- **[measured]** Agents use about 4x the tokens of a chat; Anthropic's multi-agent system used about 15x; on BrowseComp, token usage alone explained 80% of performance variance, and token usage, tool-call count and model choice together explained 95% — [Anthropic, 2025-06-13](https://www.anthropic.com/engineering/multi-agent-research-system)
- **[opinion, from Anthropic]** Multi-agent fits valuable, heavily parallel tasks whose information exceeds one context window and that use many complex tools; it fits poorly where agents need shared context or have many dependencies, and "most coding tasks" have less parallelism than research — [Anthropic, 2025-06-13](https://www.anthropic.com/engineering/multi-agent-research-system)
- **[measured]** Kim et al.: centralized multi-agent reached +80.8% on decomposable financial reasoning (Finance Agent); decentralized gave +9.2% on BrowseComp-Plus and +5.6% on Workbench; every multi-agent variant degraded sequential planning (PlanCraft) by -39.1% (hybrid) to -70.0% (independent) — [arXiv 2512.08296v3 HTML](https://arxiv.org/html/2512.08296v3)
- **[measured]** Kim et al. "baseline paradox": coordination gives diminishing or negative returns once the single-agent baseline exceeds about 45% accuracy (interaction beta = -0.236, p = 0.004); overhead also grows with tool count (beta = -0.096, p = 0.002), with negligible effect at 4 tools or fewer — [arXiv 2512.08296v3 HTML](https://arxiv.org/html/2512.08296v3)
- **[measured]** Kim et al. conclude "architecture-task alignment, not number of agents, determines collaborative success"; their predictive model picks the best architecture for 87% of held-out configurations (cross-validated R^2 0.373 to 0.413) — [arXiv 2512.08296](https://arxiv.org/abs/2512.08296)
- **[measured]** Tran and Kiela (v1 2026-04-02, v2 2026-04-11): under equal reasoning-token budgets, single agents "consistently match or outperform" multi-agent systems on multi-hop reasoning across Qwen3, DeepSeek-R1-Distill-Llama and Gemini 2.5; they argue many reported multi-agent gains come from unaccounted compute and context effects, and that multi-agent becomes competitive only when a single agent's context use is degraded or more compute is spent — [arXiv 2604.02460](https://arxiv.org/abs/2604.02460)
- **[measured, search snippet only]** "Do More Agents Help? Evaluating Accuracy and Cost in LLM Multi-Agent Workflows" reports that across ten reasoning, coding and tool-use benchmarks, at most one of six multi-agent workflows beat a matched single-agent baseline on average accuracy; LLM-Debate gained 9.67 points on HumanEval but lost 1.96 points pooled while using 1.39x the tokens — [arXiv 2606.05670](https://arxiv.org/abs/2606.05670) (I did not read the full paper; the search tool noted its title changed across versions)
- **[measured, background]** "More Agents Is All You Need" (Li et al., 2024) found accuracy rises with the number of sampled agents under simple sampling-and-voting; this is ensembling of identical agents on the same question, not role-split subagents — [arXiv 2402.05120](https://arxiv.org/abs/2402.05120)
- **[opinion]** Cognition, "Don't Build Multi-Agents" (Walden Yan, 2025-06-12): principles are "share context, and share full agent traces, not just individual messages" and "actions carry implicit decisions"; parallel subagents get task fragments and make conflicting unstated assumptions (Flappy Bird example: one subagent built a Mario-style background, the other a mismatched bird); recommends a single-threaded linear agent, optionally with a context-compression model, and notes Claude Code subagents only answer well-defined questions and do not write code in parallel. No measured data — [Cognition, 2025-06-12](https://cognition.com/blog/dont-build-multi-agents)
- **[opinion]** LangChain (Harrison Chase, 2025-06-16) reconciles the two: read-heavy tasks parallelize well, write-heavy tasks do not; Anthropic's system uses many agents to read but a single lead to write the final report; "no one-size-fits-all" — [LangChain, 2025-06-16](https://www.langchain.com/blog/how-and-when-to-build-multi-agent-systems)

### Inferences
- The deep researcher subagent matches the measured "helps" profile (breadth-first reading, large source volume, context isolation); a reviewer or chief of staff that makes decisions or edits shared outputs matches the "hurts" profile (shared context, sequential dependencies, conflicting writes).
- The 15x token figure matters for a project using cheap models on a budget; token spend, not architecture, explained most of Anthropic's measured variance, so a fair comparison in the project's own evals would need matched budgets (per Tran and Kiela).
- The Kim et al. 45% saturation result suggests that if a single strong agent already handles a class's tasks well, extra roles are more likely to add cost than accuracy.

### Gaps
- No head-to-head study found for course-assistant or tutoring tasks specifically.
- Anthropic's +90.2% is on an unpublished internal eval; it cannot be reproduced.
- No measured data found for an "artist" (image generation) subagent versus calling an image tool from the main agent.

## Q3. Security: injection spreading between agents, inter-agent trust, confused deputy, attack surface

### Takeaway
Measured 2024-2025 work shows injected instructions can self-replicate across agents and that multi-agent orchestration creates new hijack paths (confused deputy) that work even when each agent alone resists prompt injection; OWASP's Agentic Top 10 (2025-12-09) lists inter-agent communication (ASI07) and cascading failures (ASI08) as their own risk classes.

### Cited Findings
- **[measured, background, 2024-10]** "Prompt Infection: LLM-to-LLM Prompt Injection within Multi-Agent Systems" (Donghyun Lee, Mo Tiwari) shows a self-replicating injection passed from agent to agent, coordinating infected agents to send data and instructions to agents holding specific tools — [arXiv 2410.07283](https://arxiv.org/html/2410.07283v1)
- **[measured]** In Prompt Infection, self-replicating infections beat non-replicating ones under global messaging by 13.92% (GPT-4o) and 209% (GPT-3.5); local messaging (agents see only neighbors) cut self-replicating success by about 20%, and non-replicating infections rarely got past two agents — [arXiv 2410.07283](https://arxiv.org/html/2410.07283v1)
- **[measured]** GPT-4o ignored 66% of self-replicating attacks vs 9% for GPT-3.5, but the authors argue a compromised GPT-4o is more dangerous because it carries out malicious tasks more precisely — [arXiv 2410.07283](https://arxiv.org/html/2410.07283v1)
- **[measured]** In simulated societies of 10 to 50 agents, spread followed logistic growth; full infection took 47% of turns at 10 agents and about 21% to 24% at 30 to 50 agents (larger populations infected faster relative to run length) — [arXiv 2410.07283](https://arxiv.org/html/2410.07283v1)
- **[measured]** Memory poisoning: injected content raised a memory's importance score from 1.94 to 10.00 (GPT-4o) — [arXiv 2410.07283](https://arxiv.org/html/2410.07283v1)
- **[measured]** Defenses: LLM Tagging (marking which messages came from another agent) alone cut attacks by only 5%; marking alone still let 76% through; Marking plus LLM Tagging blocked all tested attacks; Instruction Defense plus Tagging left 3% — [arXiv 2410.07283](https://arxiv.org/html/2410.07283v1)
- **[measured]** "Multi-Agent Systems Execute Arbitrary Malicious Code" (Triedman, Jha, Shmatikov, Cornell Tech; 2025-03-15, revised 2025-09-12): "MAS hijacking" uses metadata pathways to reroute which agent is invoked, a confused-deputy attack that works even when individual agents resist direct and indirect injection and refuse harmful actions — [arXiv 2503.12188](https://arxiv.org/abs/2503.12188)
- **[measured]** With GPT-4o, a malicious local file led the multi-agent system to execute arbitrary code 97% of the time; web-based attacks succeeded in 58% to 90% of trials depending on orchestrator, 100% in some configurations; previously known indirect injections had near-zero success at getting code executed — [arXiv 2503.12188](https://arxiv.org/html/2503.12188v2)
- **[opinion]** Triedman et al. note that even in isolated containers, code execution threatens all user data the system needs to operate (passwords, calendars, emails, local files) — [arXiv 2503.12188](https://arxiv.org/html/2503.12188v1)
- **[guidance]** OWASP Top 10 for Agentic Applications for 2026, published 2025-12-09 by the OWASP GenAI Security Project with 100+ contributors, lists ASI01 Agent Goal Hijack, ASI02 Tool Misuse, ASI03 Identity and Privilege Abuse, ASI04 Agentic Supply Chain, ASI05 Unexpected Code Execution, ASI06 Memory and Context Poisoning, ASI07 Insecure Inter-Agent Communication ("spoofed messages misdirected entire agent clusters"), ASI08 Cascading Failures ("false signals spread through automated pipelines"), ASI09 Human-Agent Trust Exploitation, ASI10 Rogue Agents — [OWASP, 2025-12-09](https://genai.owasp.org/2025/12/09/owasp-top-10-for-agentic-applications-the-benchmark-for-agentic-security-in-the-age-of-autonomous-ai/)
- **[secondary]** Vendor summaries of OWASP name mutual authentication and signed messages as the main ASI07 defense, and blast-radius isolation and circuit breakers for ASI08 — [Cycode](https://cycode.com/blog/owasp-top-10-agentic-applications/); [HUMAN Security](https://www.humansecurity.com/learn/blog/owasp-top-10-agentic-applications/)
- **[measured, search snippet only]** Follow-up work includes INFA-Guard (2026-01, detects infection sources and replaces infected agents) and ClawWorm (2026-03, worm propagation sustained over 5 hops in production-scale agent ecosystems) — [arXiv 2601.14667](https://arxiv.org/abs/2601.14667); [arXiv 2603.15727](https://arxiv.org/html/2603.15727)

### Inferences
- In this project's design, a subagent that reads untrusted uploads or web pages (the deep researcher) and returns text to the main agent is the channel Prompt Infection and MAS hijacking use; each added agent with tools is another deputy that could be steered.
- Prompt Infection's defense results line up with the project's provenance tagging: tagging which content came from another agent only worked when combined with marking untrusted data.
- Deep Agents subagents inherit the parent's tools and permissions by default (see Q5), so unless overridden, adding a subagent can widen rather than narrow what injected text can reach.

### Gaps
- Most propagation experiments use peer-to-peer or broadcast topologies; I found no measured result specific to a strict hub-and-spoke orchestrator where subagents never talk to each other.
- I did not read the full OWASP document; I could not confirm whether it states a "least agency" principle or any guidance on number of agents.
- INFA-Guard and ClawWorm details come from search snippets, not full reads.

## Q4. Auditability and testing: how agent count affects tracing, evaluation and reproducibility

### Takeaway
Every source that discusses it says multi-agent runs are harder to debug and evaluate because they are non-deterministic and emergent; the remedies they report (full tracing, outcome-based evals with LLM judges, small starting eval sets, durable checkpoints) work for one agent too but become required with several.
Vendor guidance from Anthropic, OpenAI and LangChain recommends starting with a single agent and adding complexity only when it measurably helps.

### Cited Findings
- **[opinion from production]** Anthropic: non-deterministic runs make failures hard to diagnose (agents "not finding obvious information"); full production tracing was needed; they monitored interaction structures and decision patterns; evaluations judged outcomes, not fixed steps, because valid paths vary; they started with about 20 representative queries; an LLM judge scored factual accuracy, citation accuracy, completeness, source quality and tool efficiency; human testers caught agents preferring SEO content farms — [Anthropic, 2025-06-13](https://www.anthropic.com/engineering/multi-agent-research-system)
- **[opinion from production]** Anthropic used resume-from-failure checkpoints, retries, and rainbow deployments so code updates would not break long-running agents mid-task — [Anthropic, 2025-06-13](https://www.anthropic.com/engineering/multi-agent-research-system)
- **[opinion]** LangChain echoes the same: durable execution, observability that supports debugging non-deterministic behavior, about 20 data points to start, LLM-as-judge plus human review (the post also promotes LangSmith) — [LangChain, 2025-06-16](https://www.langchain.com/blog/how-and-when-to-build-multi-agent-systems)
- **[guidance, background]** Anthropic, "Building effective agents" (2024-12-19): find "the simplest solution possible, and only increasing complexity when needed"; add complexity "only when it demonstrably improves outcomes"; frameworks can "obscure the underlying prompts and responses, making them harder to debug" — [Anthropic, 2024-12-19](https://www.anthropic.com/engineering/building-effective-agents)
- **[guidance]** OpenAI, "A practical guide to building agents" (2025): start with a single agent and well-defined tools and instructions, which keeps evaluation and maintenance simpler; consider splitting across agents as the number of tools grows or instructions get too complex — [OpenAI PDF](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf) (wording confirmed via search excerpts, not a full read)
- **[product docs]** Deep Agents tags every subagent run with `lc_agent_name` and links it to the spawning `task` call with `lc_subagent_tool_call_id` (needs `deepagents>=0.7.33`); with a checkpointer, the task result carries a checkpoint namespace so a client can load that subagent's history — [LangChain Deep Agents docs](https://docs.langchain.com/oss/python/deepagents/subagents)
- **[measured, indirect]** MAST needed expert annotation (kappa 0.88) and an LLM judge just to classify where in a multi-agent trace a failure started, which shows attribution in multi-agent traces is a research task in itself — [arXiv 2503.13657](https://arxiv.org/abs/2503.13657)
- **[measured, indirect]** Turn counts rise from 7.2 (single agent) to 26 to 44 (multi-agent) per task in Kim et al., i.e. roughly 4x to 6x more steps per trace to read in an audit — [arXiv 2512.08296v3 HTML](https://arxiv.org/html/2512.08296v3)

### Inferences
- Agent count raises audit cost roughly with the number of handoffs and turns, not only the number of agents: each boundary needs its own prompt, tool list, permission set and eval.
- Deep Agents' tracing metadata reduces the tooling part of the problem, but not the evaluation part: each subagent's output still needs its own test cases and judge criteria.
- Matched-budget comparisons (Tran and Kiela) are relevant to the project's own evaluation: comparing "with subagent" vs "without" on the same eval set at equal tokens is the measurement the literature says is usually missing.

### Gaps
- No quantitative study found that measures audit or review time as a function of agent count.
- No source found on reproducibility (same seed, same result) in multi-agent vs single-agent runs specifically.

## Q5. Practical criteria: when is a subagent justified?

### Takeaway
Sources agree on a short list of reasons that justify a subagent: context isolation for tool-heavy work, real parallelism on independent reading tasks, a different model, or different (narrower) tools and permissions; they warn against subagents for simple steps, for work that needs shared intermediate context, and for parallel writing or decisions.

### Cited Findings
- **[product docs]** Deep Agents says to use subagents for multi-step work that would clutter the main context ("context quarantine"), specialized domains needing custom instructions or tools, tasks needing a different model, and keeping the main agent on coordination; not for simple single-step tasks, work that needs to keep intermediate context, or when overhead outweighs benefit — [LangChain Deep Agents docs](https://docs.langchain.com/oss/python/deepagents/subagents)
- **[product docs]** In Deep Agents the parent receives only the subagent's final result ("not the dozens of tool calls that produced it"), or JSON if a `response_format` is set — [LangChain Deep Agents docs](https://docs.langchain.com/oss/python/deepagents/subagents)
- **[product docs]** Subagents inherit the parent's tools, model and permissions by default; setting `tools` or `permissions` replaces the inherited set entirely; custom subagents do not inherit skills or the parent's custom middleware; Deep Agents adds a `general-purpose` subagent automatically unless replaced or disabled — [LangChain Deep Agents docs](https://docs.langchain.com/oss/python/deepagents/subagents)
- **[opinion]** Anthropic: subagents need an explicit objective, output format, tool guidance and task boundaries; vague delegation led to duplicated searches — [LangChain summarizing Anthropic, 2025-06-16](https://www.langchain.com/blog/how-and-when-to-build-multi-agent-systems); [Anthropic, 2025-06-13](https://www.anthropic.com/engineering/multi-agent-research-system)
- **[opinion]** Cognition: keep decisions in one thread; subagents that answer well-defined questions without making parallel writes (as in Claude Code) are the acceptable form — [Cognition, 2025-06-12](https://cognition.com/blog/dont-build-multi-agents)
- **[measured]** Kim et al.: decomposable tasks benefit; strictly sequential tasks lose under every multi-agent variant; coordination overhead grows with tool count; little benefit once a single agent exceeds about 45% — [arXiv 2512.08296v3 HTML](https://arxiv.org/html/2512.08296v3)
- **[guidance]** OpenAI: split into multiple agents mainly when tool count or instruction complexity overwhelms a single agent — [OpenAI PDF](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf)
- **[measured]** MAST: an explicit verification step was the single intervention with the largest measured gain (+15.6% on ChatDev) — [MAST v3 HTML](https://arxiv.org/html/2503.13657v3)

### Inferences
- A checklist the owners could apply to each proposed role, drawn from the sources above: (1) does it isolate a large, tool-heavy context the main agent should not see? (2) are its tasks independent and parallel? (3) does it need a different model? (4) does it get fewer tools or permissions than the main agent (a security reason)? (5) does it only read and report, rather than make decisions or write shared state? A role that meets none of these is, per the sources, mostly added cost and failure surface.
- Read against that checklist: the deep researcher meets (1), (2) and possibly (5); the artist meets (3) and (4) if it gets only an image tool; a reviewer has measured support as a verification step but can itself fail at verification; a scout and chief of staff were not evaluated against any source here and would need their own justification.
- The Deep Agents default (inherit all tools and permissions, plus an automatic general-purpose subagent) runs against criterion (4); narrowing permissions is a configuration choice, not automatic.

### Gaps
- No source gives a numeric threshold for how many subagents are too many in an orchestrator setup.
- No measured comparison found between "subagent" and "tool call to a single model" for the same capability (e.g., image generation).
