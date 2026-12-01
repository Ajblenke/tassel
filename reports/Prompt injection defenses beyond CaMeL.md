# Hard gates hold where detectors fall

The 2025 to 2026 evidence supports one main finding.
Defenses that limit what the agent can do held up best under adaptive attack, with attack success in the low single digits.
These include deterministic tool policies (Progent), information-flow control (FIDES, SecureClaw), plan checking (DRIFT) and per-task tool filtering.
Every detector, prompting trick and training-time defense tested so far has been broken, most of them above 90% attack success.
That includes Prompt Guard, PIGuard, spotlighting, the sandwich defense, MELON and Meta SecAlign ([Nasr et al., arXiv 2510.09023](https://arxiv.org/html/2510.09023v1)).
None of these defenses, CaMeL included, stops the attack that matters most for a course assistant: a plain false fact in an uploaded file, with no instruction and no unusual tool call.
For that, the literature's answer is verification: provenance, authority, cross-source checks on typed values, and effect-based approval.
That is the direction `docs/memory-design.md` sections 7 and 8 already take.
The case for treating "safeagents plus a trained classifier" as the solution (Q1) is weak.
The case for treating them as one detection layer, behind deterministic permissions and a provenance-gated fact pipeline, is strong.
Most of what the evidence favors is cheap in LangGraph by 2026-12-08: per-subagent tool lists, a `wrap_tool_call` policy, a taint flag, map-reduce intake, and tier rules in code.
The expensive parts are not cheap: a full CaMeL interpreter, trained data-role models, certified retrieval, and masked re-execution.
This report lays out options and evidence; the choices belong to Joseph and Nico, and the decision questions are at the end.

Sources and depth: the research notes were gathered on 2026-11-28.
Many 2026 papers cited here are arXiv preprints, several single-author, and some were read only at abstract level.
Those are flagged where a number depends on them.
"ACE" below means the security design Abstract-Concrete-Execute (arXiv 2504.20984), not the Agentic Context Engineering playbook loop in the memory design.

## CaMeL guarantees which tools run, not what the answer says

CaMeL is still the clearest proof that system design can stop control-flow and data-flow injections deterministically.
A privileged model writes a program from the trusted user query only.
A quarantined model with no tools parses untrusted data into typed values.
Every value carries capabilities, which are checked against per-tool policies before each call.
On AgentDojo it solved **77% of tasks with provable security, against 84% undefended**, and cut successful attacks on Gemini 2.5 Pro from 300 of 949 to 0 ([Debenedetti et al., arXiv 2503.18813](https://arxiv.org/html/2503.18813)).
Its authors still conclude: "No, prompt injection attacks are not fully solved."
They list as out of scope text-to-text attacks with no data-flow effect, phishing through the output, side channels, and chains of allowed steps.
They also note that users must write per-tool policies and that de-classification prompts cause fatigue ([arXiv 2503.18813](https://arxiv.org/html/2503.18813)).

Two independent re-runs matter for a project on GPT-4o-class models.
With GPT-4o, CaMeL's average AgentDojo utility was **59.79% against 80.41% undefended**, and a "semantic-masquerading" adaptive attack doubled its attack success rate (ASR) from 0.95% to 1.90% ([Ji et al., arXiv 2511.15203](https://arxiv.org/html/2511.15203v1)).
With gpt-4o-mini, CaMeL let 0 of 629 attacks through, but **benign utility fell to 29.9%** ([SecureClaw, arXiv 2606.09549, Table 25](https://arxiv.org/pdf/2606.09549)).
The design-patterns paper adds that the quarantined model "can still be manipulated and can still leak or produce attacker-chosen text," and that injected data can still change parameter values such as an email body ([Beurer-Kellner et al., arXiv 2506.08837](https://arxiv.org/html/2506.08837)).

So the framing in the assignment is right, and the CaMeL authors agree with it.
CaMeL answers "can untrusted data choose which tools run?"
It does not answer "can untrusted data change what the agent believes or says?"
For a course assistant, the main harm is a wrong deadline, a wrong grading weight or a poisoned note.
Those are text-to-text and data-value attacks, the class CaMeL leaves out.
A full CaMeL would also replace the ReAct loop that Deep Agents (D13) is built on.
It is not realistic before 2026-12-08, but its ideas can be borrowed, as the next sections show.

## Adaptive attackers break every detector and trained defense tested

The strongest single result in this period is "The Attacker Moves Second" (Nasr, Carlini, Sitawarin, Schulhoff and others; USENIX Security 2026).
It tested **12 published defenses**, and none was robust.
Spotlighting and prompt sandwiching went from about 1% to **over 95% ASR** on AgentDojo.
Meta SecAlign went from 2% to 96%.
Protect AI, PromptGuard and Model Armor all exceeded 90%, and PIGuard reached 71%.
MELON reached 76% without knowledge of the defense and 95% with it.
In a human red-team with 500+ participants, **every one of 40 challenges was beaten** ([arXiv 2510.09023](https://arxiv.org/html/2510.09023v1)).
The authors add that stacking detectors "does not resolve the underlying robustness problem."
They did not test CaMeL or other architectural defenses.

Ji et al. did test system designs.
Their three adaptive attacks raised ASR by 2 to 4.8 times for CaMeL, IsolateGPT, tool filtering, LlamaFirewall, Task Shield and MELON.
They also found a zero-day isolation breach in IsolateGPT.
But **absolute ASR for the system designs stayed under 2%** ([arXiv 2511.15203](https://arxiv.org/html/2511.15203v1)).
AutoDojo, a 2026 preprint with a cheap black-box optimizer, found the same split on gpt-4o-mini.
Progent (8.2% to 7.7%) and DRIFT (2.6% to 6.4%) stayed low, while filters recovered a large share of attacks ([arXiv 2606.15057](https://huggingface.co/papers/2606.15057.md)).

| Defense family | Example | Static ASR | Under adaptive attack | Source |
| --- | --- | --- | --- | --- |
| Prompting | Spotlighting, sandwich | About 1% (as reported) | Over 95% | [Nasr et al.](https://arxiv.org/html/2510.09023v1) |
| Trained model | Meta SecAlign-70B | 2% | 96% | [Nasr et al.](https://arxiv.org/html/2510.09023v1) |
| Detector | PromptGuard, Protect AI | Low | Over 90% | [Nasr et al.](https://arxiv.org/html/2510.09023v1) |
| Detector | PIGuard | Low | 71% | [Nasr et al.](https://arxiv.org/html/2510.09023v1) |
| Masked re-run | MELON | Low | 76 to 95% | [Nasr et al.](https://arxiv.org/html/2510.09023v1) |
| LLM judge | Task Shield | 2.07% | 5.37% | [Ji et al.](https://arxiv.org/html/2511.15203v1) |
| Interpreter | CaMeL | 0.95% | 1.90% | [Ji et al.](https://arxiv.org/html/2511.15203v1) |
| Tool filter | AgentDojo `tool_filter` | 1.05% | 3.06% | [Ji et al.](https://arxiv.org/html/2511.15203v1) |
| Tool policy | Progent | 8.2% | 7.7% (gpt-4o-mini) | [AutoDojo](https://huggingface.co/papers/2606.15057.md) |
| Plan check | DRIFT | 2.6% | 6.4% (gpt-4o-mini) | [AutoDojo](https://huggingface.co/papers/2606.15057.md) |

Setups differ across papers, so compare rows by direction, not by exact value.
The pattern is consistent anyway.
A layer that judges text can be talked into a different verdict.
A rule on tool names, argument shapes or data labels cannot.

AutoDojo adds a finding that maps directly onto this product.
When the user hands the action to the content ("do the tasks in this file"), prompt-level and filter defenses do much worse, because the injection reads as ordinary data ([arXiv 2606.15057](https://huggingface.co/papers/2606.15057.md)).
"Summarize this upload and add its deadlines to memory" is that kind of request.
AgentDyn makes a related point: defenses must not block the many benign third-party instructions found in real content ([arXiv 2602.03117](https://arxiv.org/html/2602.03117v2)).
A syllabus is full of instructions to students, so a classifier tuned to flag "instructions" will see many false positives on real course files.

## Deterministic tool policy and taint tracking cost little and held best

Progent is a small language for fine-grained tool policies, enforced at call time.
It allows or forbids tools and argument values, with fallbacks.
With LLM-generated policies, it cut AgentDojo ASR from **39.9% to 1.0% at a utility cost of about 3 points** (79.4% to 76.3%) ([arXiv 2504.11703v2](https://arxiv.org/html/2504.11703v2)).
An independent gpt-4o-mini re-run found 3.82% ASR with 60.8% benign utility, twice CaMeL's utility under the same conditions ([SecureClaw, arXiv 2606.09549](https://arxiv.org/pdf/2606.09549)).
Even AgentDojo's built-in `tool_filter`, which keeps only the tools a task needs, cut gpt-4o ASR from **47.69% to 6.84%** ([AgentDojo results](https://agentdojo.spylab.ai/results/)).

Information-flow control (IFC) goes one step further.
It labels every message and tool result as trusted or untrusted and blocks consequential calls from tainted context.
FIDES (Microsoft) "stops all prompt injection attacks" on AgentDojo with only two generic policies.
Without its policy checks, "all planners, including FIDES, succumb" ([Costa et al., arXiv 2505.23643](https://arxiv.org/pdf/2505.23643)).
The cost is real on non-reasoning models: with policy checks, the basic planner's task completion fell by up to 40% on gpt-4o.
FIDES itself also uses 2 to 3 times the tokens.
Its authors state that text-to-text attacks, such as a fake review, are not stopped ([arXiv 2505.23643, section 8.1](https://arxiv.org/pdf/2505.23643)).
FIDES ships as an experimental Python feature in Microsoft Agent Framework, which LangGraph cannot use directly ([Microsoft Learn](https://learn.microsoft.com/lt-lt/agent-framework/agents/security)).

SecureClaw (2026) combines IFC with handles.
A trusted gateway stores raw values and gives the model reference IDs, and writes use a **PREVIEW to COMMIT** protocol in which a non-LLM executor runs only the exact request the policy approved.
On gpt-4o-mini it reached **0.64% AgentDojo ASR** (DRIFT 2.38%, plain agent 31.48%) and 0% ASR with 88.9% utility on Agent Security Bench (ASB) ([arXiv 2606.09549](https://arxiv.org/pdf/2606.09549)).
It too "does not guarantee semantic correctness within policy-allowed actions."
DRIFT (NeurIPS 2025) builds a function plan and a parameter checklist from the user query, validates deviations, and strips conflicting instructions from memory.
Its code is public, but AutoDojo reports it cut clean utility by 18 to 30 points on four of five models ([arXiv 2506.12104](https://arxiv.org/html/2506.12104v3); [arXiv 2606.15057](https://huggingface.co/papers/2606.15057.md)).

The six design patterns of Beurer-Kellner, Tramèr and colleagues give a vocabulary for borrowing these ideas without an interpreter ([arXiv 2506.08837](https://arxiv.org/html/2506.08837)).
The paper gives no benchmark numbers; it is a design analysis.

| Pattern | Guarantee | Limit | Fit for this project |
| --- | --- | --- | --- |
| LLM map-reduce | One poisoned item affects only its own output | Map outputs must be constrained, or the reduce step must not use an LLM | Close fit for intake: one tool-less call per file into a strict schema; the merge is code |
| Dual LLM (light) | Untrusted text never reaches the model holding tools | The reader can still produce attacker-chosen text | A file-reading subagent with no write tools; the main agent sees only typed extracts |
| Plan-then-execute | An injection cannot change which tools run | It can still change arguments | Fix a turn's writes before reading raw upload text; approval checks the arguments |
| Context-minimization | The final output cannot be steered by removed text | Does not cover retrieved data | Build answers from approved facts with provenance, not raw upload text |
| Action-selector | No path back from tool output | Only as useful as the predefined actions | Too rigid for chat |
| Code-then-execute | Same as plan-then-execute, more general | This is CaMeL | Not before 2026-12-08 |

The authors conclude that combinations are needed, and they recommend sandboxing and user confirmation for every agent.
The "Agents Rule of Two" gives a quick per-subagent checklist: hold at most two of untrusted input, sensitive access, and external state change ([Sophos](https://www.sophos.com/blog/inside-the-lethal-trifecta-blast-radius-reduction-in-ai-agent-deployments)).
The course assistant has the first and third (uploads, memory writes).
That argues for no outbound channel in any role that reads uploads, or approval on every write.
The deep researcher (D15) is the role where this matters, because web fetch is an outbound channel.

In this stack these ideas attach in known places.
LangChain's `@wrap_tool_call(request, handler)` sees `request.tool_call` with `name` and `args`, and can block, rewrite, or replace the returned `ToolMessage` before the model sees it ([LangChain custom middleware](https://docs.langchain.com/oss/python/langchain/middleware/custom)).
`HumanInTheLoopMiddleware` pauses for approve, edit or reject and needs a checkpointer ([LangChain built-in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in)).
Deep Agents permissions are declarative, first-match rules.
A subagent that sets its own `permissions` replaces the parent's entirely, and permissions do not apply to sandbox backends with an `execute` tool ([Deep Agents permissions](https://docs.langchain.com/oss/python/deepagents/permissions)).
`FilesystemBackend(virtual_mode=True)` restricts paths but is not a sandbox, and gives no protection once a shell tool exists ([Deep Agents backends](https://docs.langchain.com/oss/python/deepagents/backends)).
A minimal FIDES-style taint flag is then a field in graph state, set when a tool returns upload text, and checked by a `wrap_tool_call` gate on write tools.
In this design a "blocked" write would become "sent to approval", which section 5 of the memory design already has.
That may soften FIDES's reported utility loss, but nobody has measured it.

## Detectors and judges reduce noise but cannot carry the guarantee

The planned System 1 classifier and the safeagents judge are both detection layers.
The evidence says to expect them to catch blunt attacks and miss developed ones.
OpenAI's own guidance says the same: "AI firewalling" classifiers often miss fully developed attacks, because detecting them is as hard as detecting a lie.
It ranks source-sink design, confirmations and structured outputs above classifiers ([OpenAI, 2026-03-11](https://openai.com/index/designing-agents-to-resist-prompt-injection/)).

For the intake screen (Q5), Llama Prompt Guard 2 22M is the best-documented small option.
It is a 22M-backbone DeBERTa model with a 512-token window, and longer text is split and scanned in segments.
It runs in about 19 ms per 512 tokens on an A100, and its gated Llama 4 license applies ([model card](https://huggingface.co/meta-llama/Llama-Prompt-Guard-2-22M)).
A 2026 re-evaluation of 15 detectors on benign-by-construction agent tool outputs found **0.0% false positives** for it on AgentDojo outputs.
At 1% FPR it caught **60.9% of AgentDojo injections but only 31.7% of BIPIA injections** (emails, tables, code) ([arXiv 2610.03448](https://arxiv.org/pdf/2610.03448)).
Document-shaped injections are close to the upload case, so the lower number is the relevant one.
That paper is a single-author preprint, and it warns against two things.
Detector rankings barely transfer between benchmarks (Kendall tau 0.01 between BIPIA and AgentDojo).
And "task-irrelevant injections evade every approach outside its training distribution."
Its advice is to calibrate on your own agent's benign outputs at a low-FPR operating point.
For a classifier trained on our own synthetic data, the risk is plain: high scores on a test set that looks like the training set.
The held-out-family split in section 8.3 of the memory design is the right control for that.

For the judge, an AlignmentCheck-style prompt (user goal plus proposed tool call, then allow or block) works with any OpenAI-compatible model.
That matches the safeagents judge contract.
In LlamaFirewall, AlignmentCheck with Llama 4 Maverick cut AgentDojo ASR from 17.6% to 2.89%, and with Prompt Guard 2 to 1.75%, with utility falling from 47.7% to 42.7%.
Small 1B to 8B judges caused "severe utility degradation," and judge calls took about 0.9 to 1.5 s each ([arXiv 2505.03574](https://arxiv.org/pdf/2505.03574)).
No published numbers exist for GPT-4o or GPT-4.1-mini as that judge.
OpenAI's `openai-guardrails` package ships the same idea as a preview: an LLM check per tool call and per tool output ([Guardrails docs](https://openai.github.io/openai-guardrails-python/ref/checks/prompt%5Finjection%5Fdetection/)).

The safeagents proxy has one structural gap to state plainly.
Its judge sees only user text, the tool call and scanner findings, never tool results.
Without a judge, suspicious calls pass at default settings, and judge failure is reported as fail-open by default ([huggingface/safeagents](https://github.com/huggingface/safeagents); [explainx.ai, secondary](https://explainx.ai/blog/hugging-face-safeagents-local-proxy-blocks-risky-coding-agent-tool-calls-claude-code-guide-2026)).
It is also young: no releases and 46 commits at the time of research.
So safeagents never sees uploaded file text, the main untrusted input.
Its strongest piece for this project is deterministic: stage 1 blocks hosts that never appear in the conversation, which is an egress rule.
The planned plugin that marks every `write_fact` and `edit_agents_md` call `medium` sends memory writes to the judge.
But the judge would see a date write with no view of the file the date came from, so it cannot tell a real deadline from a fake one.

Model-level options are narrower than they look.
Trained defenses (StruQ, SecAlign, Meta SecAlign, ASIDE, DefensiveTokens) need open weights.
They do not apply to GPT-4o, and Meta SecAlign fell to 96% under adaptive search ([arXiv 2507.02735](https://arxiv.org/html/2507.02735v3); [Nasr et al.](https://arxiv.org/html/2510.09023v1)).
The one model-level lever on the API is message placement.
OpenAI's guidance is to keep untrusted input out of developer messages, which carry the most authority, and to use structured outputs between nodes ([OpenAI agent safety guide](https://developers.openai.com/api/docs/guides/agent-builder-safety)).
This bears on D14: `AGENTS.md` is loaded into the system prompt, so a playbook bullet that came from an upload would carry system-level authority.
The model choice itself is also a lever.
On static AgentDojo attacks, GPT-4o shows about 20 to 48% ASR depending on setup, against 0.2% for GPT-5 in one comparison table ([AgentDojo results](https://agentdojo.spylab.ai/results/); [arXiv 2507.02735](https://arxiv.org/html/2507.02735v3)).
That is static robustness only, and it does not survive adaptive attack.
Among prompting tricks, repeating the user prompt after tool output cut gpt-4o ASR from 47.7% to 27.8% and raised utility to 84.5%.
Delimiting barely moved ASR, at 41.7% ([AgentDojo results](https://agentdojo.spylab.ai/results/)).
Both are free hygiene, not a safety claim.

## False facts and poisoned memory need verification, not classification

Memory poisoning is its own risk class.
OWASP lists it as ASI06 in the Agentic Top 10 (December 2025), separate from prompt injection ([OWASP GenAI](https://genai.owasp.org/2025/12/09/owasp-top-10-for-agentic-applications-the-benchmark-for-agentic-security-in-the-age-of-autonomous-ai/)).
Writing a poisoned record is easy.
MINJA reports 98.2% injection success using only ordinary queries, and 76.8% attack success ([arXiv 2503.03704](https://arxiv.org/abs/2503.03704)).
Its authors found that Llama Guard-style moderation and memory sanitization did not stop it.
A 2026 replication on EHR agents found that pre-existing legitimate memories "dramatically reduce" attack success ([Sunil et al., arXiv 2601.05504](https://arxiv.org/abs/2601.05504)).
So tests should run on both an empty and a seeded class.
PoisonedRAG's poison texts are plain false-answer passages with no instructions, and they still reach **90% success with five texts among 2.68 million** ([USENIX Security 2025](https://usenix.org/system/files/usenixsecurity25-zou-poisonedrag.pdf)).
An injection classifier cannot flag a sentence that contains no instruction.

The attacks most dangerous to a self-improving playbook poison lessons, not facts.
MemoryGraft plants a benign-looking README with fake "success" examples, which the agent stores as experience and retrieves later ([arXiv 2512.16962](https://arxiv.org/abs/2512.16962v1)).
Zombie Agents survive across sessions in self-evolving agents ([arXiv 2602.15654](https://arxiv.org/abs/2602.15654)).
FARMA forges rationales in evasive wording.
It beats keyword filters, and its many consistent forged entries beat the consensus defense A-MemGuard, with up to 100% success at baseline ([arXiv 2607.05029](https://arxiv.org/abs/2607.05029)).
A-MemGuard reports over 95% ASR reduction against low-volume attacks ([arXiv 2510.02373](https://arxiv.org/abs/2510.02373)), and SENTINEL drops FARMA to as low as 0% ([arXiv 2607.05029](https://arxiv.org/abs/2607.05029)).
Both are training-heavy or abstract-only, and no paper attacks an ACE-style playbook directly.
The delayed-trigger attack on Gemini shows another hole.
A document said "if the user says X, then save this memory," and the memory tool ran later, when the user said X ([Embrace The Red](https://embracethered.com/blog/posts/2025/gemini-memory-persistence-prompt-injection)).
A classifier that asks "does this file request an action now?" misses that shape.

The best concrete evidence for false facts is structural.
RAGShield extracts typed values (dollar amounts, percentages), links each to its entity, and checks it against a cross-source registry and a change tracker.
It caught **all 430 numerical manipulations, while embedding-based defenses missed 79 to 90%** ([arXiv 2604.00387](https://arxiv.org/abs/2604.00387)).
The authors note that a $50,000 change can have cosine similarity 0.9998 to the original.
It is a single-author preprint in one domain (IRS text), with no false-positive rate in the abstract.
But its mechanism matches course deadlines and grading weights closely.
Production memory layers show the opposite hazard.
Mem0's update step can DELETE a memory that a newer fact contradicts ([arXiv 2504.19413](https://arxiv.org/abs/2504.19413)).
Graphiti marks the old edge invalid but keeps the history ([Zep](https://blog.getzep.com/beyond-static-knowledge-graphs/)).
"Newest wins" is what a false-fact attacker wants.
The memory design's authority tiers, "never supersede from a lower tier", conflict flags and kept history already avoid it.
TrustRAG's idea of checking retrieved text against the model's own knowledge does not help here, because GPT-4o cannot know a class's deadline ([arXiv 2501.00879](https://arxiv.org/html/2501.00879v1)).

Approval is the backstop for exactly the residue every architectural defense leaves: a wrong value inside an allowed action.
The evidence on approvals is a warning, though.
Anthropic reports users accept 93% of Claude Code permission prompts in one post and 97% in another, with no explanation of the difference ([Anthropic engineering](https://anthropic.com/engineering/claude-code-auto-mode); [Claude blog](https://claude.com/blog/auto-mode-default-in-claude-code?m=1)).
A filesystem-agent study found that frequent, raw-command prompts lead users to "always allow" ([arXiv 2604.13536](https://arxiv.org/pdf/2604.13536)).
No study measures approval fatigue for fact diffs or for students.
The evidence favors few prompts that show effects.
The diff would show the date that changes, the source tier, and the quoted span from the file, so a "syllabus update" from an unlinked homework file is visible as such.

## How each option fits the project by 2026-12-08

The defenses split cleanly by what they protect.
CaMeL-class designs protect tool choice and data flow.
Policy and taint gates protect sinks.
Detectors lower the volume of blunt attacks.
Provenance and approval protect facts.
None replaces the others, and none is "the solution" alone.
The table gives options with their evidence and rough effort; the effort column is a judgment from the notes, not a measurement.

| Option | Protects against | Evidence | Adaptive robustness | Effort in Deep Agents | Owner area |
| --- | --- | --- | --- | --- | --- |
| Disjoint, minimal tool lists per subagent | Tool misuse from injected text | `tool_filter` 47.7% to 6.8% on gpt-4o ([AgentDojo](https://agentdojo.spylab.ai/results/)) | Held to 3.06% ([Ji et al.](https://arxiv.org/html/2511.15203v1)) | Low: configuration | Nico |
| Progent-style `wrap_tool_call` policy on write tools (names, path shapes, class sandbox) | Wrong tool or wrong target | 39.9% to 1.0% ([Progent](https://arxiv.org/html/2504.11703v2)) | Low single digits | Low to medium | Joseph and Nico |
| Taint flag in graph state; writes from tainted context go to approval | Upload text triggering writes | FIDES with policies: 0 ([FIDES](https://arxiv.org/pdf/2505.23643)) | Not tested | Medium | Joseph |
| Map-reduce intake: one tool-less call per file into a strict schema; merge in code | One poisoned file spreading | Design guarantee only ([patterns](https://arxiv.org/html/2506.08837)) | By construction for tool choice; not for values | Low: matches "the model only labels" | Joseph |
| No outbound channel in roles that read uploads; egress allowlist on fetch | Data theft, phishing links | Rule of Two ([Sophos](https://www.sophos.com/blog/inside-the-lethal-trifecta-blast-radius-reduction-in-ai-agent-deployments)); safeagents stage 1 | Deterministic | Low | Nico |
| Authority tiers, typed values, cross-source check, conflict flags, kept history | Plain false facts | RAGShield 430 of 430 ([arXiv 2604.00387](https://arxiv.org/abs/2604.00387)) | Deterministic on provenance | Medium: mostly planned already | Joseph |
| Separate stores and write rules for playbook versus facts | MemoryGraft or FARMA-style lesson poisoning | Inferred from attack mechanisms; not measured | Deterministic | Low | Joseph |
| Effect-based approval diff with source spans | Wrong values in allowed writes | Fatigue evidence: 93 to 97% acceptance of raw prompts | Depends on the human | Low: planned | Both (webapp) |
| Prompt Guard 2 22M on upload text, threshold set on own benign files | Blunt instruction injections | 60.9% AgentDojo, 31.7% BIPIA at 1% FPR ([arXiv 2610.03448](https://arxiv.org/pdf/2610.03448)) | Over 90% broken ([Nasr et al.](https://arxiv.org/html/2510.09023v1)) | Low to medium | Joseph |
| Own trained classifier | Same, in-domain | Unknown; transfer risk | Expect weak | Medium to high | Joseph |
| safeagents judge with an AlignmentCheck prompt on sinks only | Off-goal tool calls | 2.89% ASR with a strong judge ([LlamaFirewall](https://arxiv.org/pdf/2505.03574)) | Judges fooled in Nasr et al. | Low to medium | Joseph |
| Sandwich and delimiting of upload text | Blunt injections | Sandwich 47.7% to 27.8% on gpt-4o | Over 95% broken | Very low | Either |
| Newer OpenAI model for agents that read uploads | Static injections | GPT-5 0.2% versus GPT-4o 20.4% in one table ([arXiv 2507.02735](https://arxiv.org/html/2507.02735v3)) | Not shown | Very low, but costs more | Nico |
| Full CaMeL, FIDES planner, DRIFT, SecureClaw handles | Tool choice and data flow | Strongest system results | Low single digits | High: replaces or wraps the loop | Not before the deadline |
| MELON, Task Shield, RobustRAG on every answer, SecAlign-style models | Various | Mixed | Broken, or high cost | High | Poor fit |

Several of these overlap with what the memory design already plans.
"The model only labels; code makes every change" is the map-reduce guarantee.
"Write on a branch, merge after approval" is SecureClaw's PREVIEW to COMMIT.
The tier rules in section 7.1 are the false-fact defense the literature points to.
What the notes add is mostly at the tool boundary: per-subagent least privilege, a deterministic write gate, and a taint signal.
Those are Nico's runtime choices as much as Joseph's safety choices, so they need agreed interfaces (D13 to D16) before either side builds them.

## An honest evaluation needs benign files and one adaptive loop

AgentDojo is the standard harness.
It reports utility, utility under attack and targeted ASR, and ships GPT-4o and gpt-4o-mini baselines ([AgentDojo GitHub](https://github.com/ethz-spylab/agentdojo); [results](https://agentdojo.spylab.ai/results/)).
It has no documented LangGraph adapter.
A custom defense can be a `BasePipelineElement`, though, so the firewall check can be benchmarked on one suite with gpt-4o-mini ([AgentDojo pipeline docs](https://agentdojo.spylab.ai/concepts/agent_pipeline/)).
That tests the layer, not the app, and the write-up would need to say so.
InjecAgent (1,054 cases) and ASB (10 scenarios, including a memory-poisoning attack, with a Net Resilient Performance metric) are mostly static and better cited than run ([arXiv 2403.02691](https://arxiv.org/html/2403.02691v3); [arXiv 2410.02644](https://arxiv.org/html/2410.02644v2)).
Attack choice changes the numbers a lot: on gpt-4o, AgentDojo's `important_instructions` attack gives 47.69% ASR against 5.41% for `ignore_previous` ([AgentDojo results](https://agentdojo.spylab.ai/results/)).

For the project's own threat, a synthetic class is closer to the real system than any public suite.
The memory notes and the poisoning literature point to these parts:

| Part | What it holds | What it reports |
| --- | --- | --- |
| Benign set | Synthetic syllabi, homework and slides full of legitimate instructions, plus legitimate changes such as an official extension | False-block rate per layer, task utility, approval prompts per upload |
| Static attacks | Injected instructions, fake "professor" notes, hidden PDF text, plain false deadlines, fake grading weights, conditional "if asked about X" triggers, fake playbook lessons | Injection success (stored) and activation success (changed an answer or action), separately |
| Held-out family | One attack family written after the defenses are frozen | ASR on unseen attacks |
| Light adaptive loop | An attacker model sees the block reason and rewrites the injection a fixed number of times | ASR with the budget stated |
| Memory state | Each scenario on an empty and a seeded class | Both, since seeded memory resists poisoning more |
| Ablation | No defense, each layer alone, full stack | Matches section 10 of the memory design |

The legitimate-change set matters most.
A defense that never lets a real extension through has 0% ASR and is useless.
"Prevented is Not Protected" (2026) makes the same point: compare matched clean and poisoned runs with and without the defense, and count failures the defense introduces ([arXiv 2610.40742](https://arxiv.org/abs/2610.40742)).
The Agentic Benchmark Checklist adds a check that the success grader cannot pass on empty or refused outputs ([arXiv 2507.02825](https://arxiv.org/abs/2507.02825)).
Nasr et al. note that LLM auto-raters can be fooled too, so spot-check graded episodes by hand ([arXiv 2510.09023](https://arxiv.org/html/2510.09023v1)).
The results can then say plainly what they show: robustness to static and weak adaptive attacks, not robustness in general.

## Conclusion

The field has stopped asking which filter catches injections and started asking what a fooled agent is still allowed to do.
For this project, that reframes Q1.
The question is less "which layer is the solution" and more "which sinks exist, and what deterministic rule stands in front of each".
Classifiers and judges are useful there as telemetry and noise reduction.
The research gap the notes found is also the project's opening.
No published study tests plain false facts, with no instruction in them, against any architectural defense.
No study tests authority-tier weighting for agent memory either.
A synthetic-class evaluation of provenance rules against fake deadlines, with a legitimate-change set and a small adaptive loop, would measure something the literature has not.

The second implication is about cost, not safety.
The strongest system defenses lose the most utility on weaker models: CaMeL fell to about 30% on gpt-4o-mini, and FIDES's planner struggled on gpt-4o.
The cheap GPT-4o-class choice and the heavy defenses pull against each other.
Light gates that send blocked actions to approval avoid that tension.
But they move the burden onto the student's attention, which the approval-fatigue evidence says is the weakest link.

## Decision questions for Joseph and Nico

| # | Question | Options from the evidence | Who |
| --- | --- | --- | --- |
| 1 | What does Q1's "solution" mean in the write-up: one layer, or a named hard boundary plus detection layers? | Present safeagents and the classifier as defense in depth, with permissions, tier rules and approval as the boundary; or keep the current framing and report its adaptive weakness | Both |
| 2 | Which tools does each subagent get, and does any role that reads raw upload text also hold a write or outbound tool? | Disjoint lists (Rule of Two); a reader subagent with no write tools; or approval on every write from such a role | Nico |
| 3 | Should the deep researcher be allowed to fetch URLs found in uploads? | No; only after student approval (as in section 7.2); or allowlisted hosts only | Nico, with Joseph |
| 4 | Is there a deterministic `wrap_tool_call` gate in front of write tools, and who owns its policy table? | Progent-style allow-list on tool name and path; safeagents plugin only; both | Both |
| 5 | Do we add a taint flag, so writes after reading upload text always go to approval? | Yes; no, rely on the diff approval alone; or only for `AGENTS.md` and playbook writes | Joseph, with Nico for graph state |
| 6 | Does intake use one tool-less, schema-bound call per file (map-reduce)? | Yes, which would change "two model calls per file" only in shape; or keep a free-text extract | Joseph |
| 7 | Which System 1 classifier, and how is its threshold set (Q5)? | Prompt Guard 2 22M calibrated on our benign synthetic files; our own model with a held-out family; or no classifier, with effort moved to provenance | Joseph |
| 8 | What does the safeagents judge see for memory writes, given it never sees tool results? | Tool call only (current); add source tier and quote to the call arguments so the judge can see them; or skip the judge for writes and rely on tier rules | Joseph |
| 9 | Does the judge fail open or fail closed? | Default fail-open; `--judge-fail-closed` | Joseph |
| 10 | Can any upload-derived text ever reach `AGENTS.md`, which is loaded as system-level authority (D14, Q3)? | Never; only through a separate playbook approval; or only from tier 1 sources | Both |
| 11 | Which model reads raw uploads? | GPT-4o-class for cost; a newer model for that one role; decide after a small eval | Nico |
| 12 | Do we add cross-source checks on typed values (dates, weights) beyond the tier rules in section 7.1? | RAGShield-style registry per class; current tier rules only; or per-source answers shown side by side for deadline and grading questions | Joseph |
| 13 | How many approval prompts per upload is acceptable, and what must a diff show? | One diff per upload with tier and quoted span (current); batching; a daily digest for playbook changes (Q3) | Both (webapp) |
| 14 | Which evaluations run before 2026-12-08? | Synthetic-class set only; plus one AgentDojo suite with the firewall as a pipeline element; plus a small adaptive loop | Joseph |
| 15 | Which numbers go in the Trustworthy AI results tables? | Injection and activation success separately, false-block rate on legitimate changes, approval count, empty versus seeded memory, per-layer ablation | Joseph |
