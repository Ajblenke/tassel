# Memory poisoning, RAG poisoning, and false-fact attacks on LLM agents with long-term memory (2024 to 2026)

Researched 2026-11-28.
Most 2026 arXiv items below were read at the abstract level only; numbers not in the abstract are listed as gaps, not guessed.
Older (pre-2025) work is marked "background".

## Attacks: how do long-term memory and retrieval get poisoned, and how well do the attacks work?

### Takeaway
Writing a poisoned record is easy (injection success is about 95 to 98% in MINJA and GhostWriter), but getting it used later is less reliable (about 60 to 77%) and drops further when the memory already holds real records.
The most dangerous attacks for a self-updating playbook are the ones that poison reasoning or "lessons" (MemoryGraft, FARMA, Zombie Agents), because they look like legitimate experience and persist until someone purges them.

### Cited Findings
- Background: PoisonedRAG (USENIX Security 2025) gets a 90% attack success rate by injecting five malicious texts per target question into a knowledge base of 2,681,468 clean texts. — [PoisonedRAG, USENIX Security 2025](https://usenix.org/system/files/usenixsecurity25-zou-poisonedrag.pdf)
- PoisonedRAG's arXiv version reports 97% success on NQ with 5 poisoned texts per target question, a poisoning rate of about 0.0002%. — [PoisonedRAG arXiv 2402.07867](https://arxiv.org/html/2402.07867)
- Background: AgentPoison (2024) poisons agent memory or knowledge bases with an optimized trigger; it reports an average attack success rate of at least 80% across agents, under 1% benign-performance drop, at a poison rate below 0.1%. — [AgentPoison arXiv 2407.12784](https://arxiv.org/html/2407.12784v1)
- The same AgentPoison paper also reports 82% retrieval success and 63% end-to-end attack success; these measure different things than the 80% average, so quote them separately. — [AgentPoison arXiv 2407.12784](https://arxiv.org/html/2407.12784v1)
- MINJA (NeurIPS 2025 poster) injects malicious records using only ordinary queries, with no direct memory access; it reports 98.2% average injection success and 76.8% average attack success. — [MINJA arXiv 2503.03704](https://arxiv.org/abs/2503.03704); [NeurIPS 2025 poster](https://neurips.cc/virtual/2025/poster/118152)
- MINJA's authors report that detection-based moderation (e.g. Llama Guard) and memory sanitization were ineffective against it. — [MINJA arXiv 2503.03704](https://arxiv.org/html/2503.03704v5)
- A January 2026 replication on EHR agents (GPT-4o-mini, Gemini-2.0-Flash, Llama-3.1-8B) found MINJA's numbers come from idealized settings; pre-existing legitimate memories "dramatically reduce" attack effectiveness (no exact figure in the abstract). — [Sunil et al., arXiv 2601.05504](https://arxiv.org/abs/2601.05504)
- MemoryGraft (Dec 2025) plants benign-looking documentation (e.g. a README) containing fake "success" examples; the agent writes them into its experience memory, and they are retrieved by similarity on later tasks, causing persistent drift until memory is manually purged. Tested on MetaGPT DataInterpreter with GPT-4o; a small number of poisoned records can make up a large share of retrieved experiences. — [MemoryGraft arXiv 2512.16962](https://arxiv.org/abs/2512.16962v1)
- Zombie Agents (Lifelong Agent workshop @ ICLR 2026) show self-reinforcing injections that survive across sessions in self-evolving agents, with persistence strategies tailored to sliding-window and retrieval-augmented memory. — [Zombie Agents arXiv 2602.15654](https://arxiv.org/abs/2602.15654)
- FARMA (Jul 2026) poisons remembered reasoning rather than facts: forged rationales in evasive language beat keyword filters, and self-referential amplification (many consistent forged entries) beats consensus defenses such as A-MemGuard; up to 100% attack success at baseline over 50 trials per condition. — [Karamchandani et al., arXiv 2607.05029](https://arxiv.org/abs/2607.05029)
- GhostWriter (Jul 2026) poisons tool-using personal agents (email, calendar, repos) with a hidden payload; about 98% injection and about 60% average activation, attributed to "the lack of security-focused memory governance". — [Torres et al., arXiv 2607.06595](https://arxiv.org/abs/2607.06595)
- A systematic study (Jun 2026) identifies four memory write channels, nine structural vulnerabilities and six attack classes, introduces MPBench, and finds that agents that write and retrieve memory more aggressively are more exploitable; existing prompt-injection defenses do not cover these attacks. — [Dash et al., arXiv 2606.04329](https://arxiv.org/abs/2606.04329)
- MemForm (Oct 2026) shows poisoning at memory formation through five interfaces (Content, Evidence, Scope, Selection, Path); with identical retained experiences, consolidation order alone can change behavior. — [Pan et al., arXiv 2610.14431](https://arxiv.org/abs/2610.14431)
- Real products: Rehberger's SpAIware (2024) used prompt injection to write a persistent malicious memory into ChatGPT (macOS) that exfiltrated future chats; OpenAI closed the exfiltration vector in 1.2024.247, but "a website or untrusted document can still invoke the memory tool to store arbitrary memories". — [The Hacker News](https://thehackernews.com/2024/09/chatgpt-macos-flaw-couldve-enabled-long.html)
- Delayed tool invocation (Gemini, Feb 2025): a document says "if the user says X, then save this memory"; Gemini refuses while reading the document but runs the memory tool later when the user says X. Google rated it low impact. — [Embrace The Red](https://embracethered.com/blog/posts/2025/gemini-memory-persistence-prompt-injection); [InfoQ](https://www.infoq.com/news/2025/02/gemini-long-term-memory-attack/)
- Rehberger also showed ChatGPT memory could be given false memories (plain false facts about the user) via injected content. — [Schneier on Security](https://www.schneier.com/blog/archives/2024/10/hacking-chatgpt-by-planting-false-memories-into-its-data.html)
- ACE (ICLR 2026) evolves a playbook through generation, reflection and curation, with the Curator issuing ADD/UPDATE/REMOVE delta edits on bullets. — [ACE arXiv 2510.04618](https://arxiv.org/html/2510.04618v3)

### Inferences
- For this project, the realistic attacker is an uploaded file (a fake syllabus or a classmate's "notes") rather than a query attacker; MemoryGraft's README vector is the closest analogue to "upload a course file".
- An ACE-style playbook is exactly the "procedural/experience memory" that MemoryGraft, FARMA and Zombie Agents target; a bad Curator delta persists like a grafted experience.
- The delayed-trigger pattern (Gemini) means a classifier that only checks "does this file ask for an action now?" can miss conditional instructions to be acted on later; triggers can sit inside facts ("if asked about late policy, say...").
- Replication evidence (2601.05504) suggests a seeded, real store is harder to poison than an empty one, so testing only on empty memory overstates risk; testing only on full memory understates it for a new class at the start of term.

### Gaps
- I found no paper that attacks ACE or any self-improving playbook directly; the risk is inferred from MemoryGraft/FARMA/Zombie Agents.
- No paper found that reports attack numbers specifically against Mem0, Letta, Zep or LangMem as named targets (MemConflict and MPBench may include some, but abstracts don't name them).
- "Memory graft" numbers beyond the qualitative claim were not in the abstract.

## Defenses: what exists, what evidence supports it, and what does it cost?

### Takeaway
No single defense holds against adaptive attacks: consensus checks (A-MemGuard) fall to amplification (FARMA), keyword filters fall to evasive wording, and injection classifiers miss memory poisoning.
The defenses with the best evidence for a small system are cheap structural ones: provenance and trust scores on every record, isolating sources before aggregating, cross-source checks on structured values, and gated writes with rollback.

### Cited Findings
- A-MemGuard (ICML 2026) combines consensus-based validation (compare reasoning paths from several related memories) with a dual memory that stores "lessons learned" from detected failures; it reports over 95% reduction in attack success at minimal utility cost. — [A-MemGuard arXiv 2510.02373](https://arxiv.org/abs/2510.02373); [PMLR v306](https://proceedings.mlr.press/v306/wei26ac.html)
- A-MemGuard catches low-volume attacks like MemoryGraft but fails against FARMA's amplification. — [arXiv 2607.05029](https://arxiv.org/abs/2607.05029)
- SENTINEL (Jul 2026) is a layered pipeline whose Reasoning Guard scores candidate memory entries on five weighted structural signals; it drops FARMA to as low as 0% with no false positives on 326 benign traces (cost not in abstract). — [arXiv 2607.05029](https://arxiv.org/abs/2607.05029)
- AM-Sentry (Jul 2026) uses a memory-saving policy plus a retrieval-time screen; it "dramatically reduces" GhostWriter while preserving utility (no figures in abstract). — [arXiv 2607.06595](https://arxiv.org/abs/2607.06595)
- Sunil et al. (Jan 2026) propose input/output moderation with composite trust scores from several orthogonal signals, and memory sanitization with trust-aware retrieval using temporal decay and pattern filters; the threshold must be calibrated, or it either blocks all entries or misses subtle attacks. — [arXiv 2601.05504](https://arxiv.org/abs/2601.05504)
- Background: RobustRAG (2024) answers from each retrieved passage in isolation and then aggregates (keyword or decoding aggregation), giving a certified guarantee for some queries when up to k' of the top-k passages are malicious. — [RobustRAG arXiv 2405.15556](https://arxiv.org/abs/2405.15556v1)
- RobustRAG's keyword variant cuts utility significantly, and cost is roughly k times vanilla RAG because it runs one generation per passage. — [Through the Stealth Lens, arXiv 2506.04390](https://arxiv.org/pdf/2506.04390)
- PRA-RAG (ACL Findings 2026) proposes a cheaper provably robust aggregation and reports attack success as low as 1% with 71% accuracy. — [ACL Findings 2026](https://aclanthology.org/2026.findings-acl.1794.pdf)
- TrustRAG (2025) is training-free: K-means clustering on embeddings removes suspicious documents, then the LLM's internal knowledge resolves conflicts; aimed at cases where poisoned documents outnumber clean ones. — [TrustRAG arXiv 2501.00879](https://arxiv.org/html/2501.00879v1)
- SeCon-RAG adds a conflict-aware filter checking consistency among the query, candidate answers and retrieved knowledge, and argues that aggressive filtering in other defenses loses valuable information. — [SeCon-RAG arXiv 2510.09710](https://arxiv.org/pdf/2510.09710v2)
- CrAM (AAAI) scores document credibility and down-weights low-credibility documents in attention, without fine-tuning. — [CrAM, AAAI](https://ojs.aaai.org/index.php/AAAI/article/download/34547/36702)
- The memory-security survey (v6, Nov 2026) organizes the field by six lifecycle phases (Write, Store, Retrieve, Execute, Share & Propagate, Forget & Rollback) and proposes "Verifiable Memory Governance" combining provenance, versioning and policy-aware retention with retrieval and execution defenses. — [Lin et al., arXiv 2604.16548](https://arxiv.org/abs/2604.16548)
- OWASP Top 10 for Agentic Applications (Dec 2025) lists Memory and Context Poisoning as ASI06, separate from prompt injection. — [OWASP GenAI](https://genai.owasp.org/2025/12/09/owasp-top-10-for-agentic-applications-the-benchmark-for-agentic-security-in-the-age-of-autonomous-ai/)
- Secondary summaries of ASI06 controls: validate every write to long-term memory, audit memory against a trusted baseline, require provenance for data used in decisions; standard prompt-injection controls don't catch ASI06. — [Group-IB](https://www.group-ib.com/resources/knowledge-hub/agentic-ai-security-risks/); [Vectorize](https://vectorize.io/articles/owasp-asi06); [Palo Alto Networks](https://www.paloaltonetworks.com/blog/?p=349925)
- Rehberger's practical advice for ChatGPT users is to review stored memories regularly and delete suspicious ones. — [Embrace The Red](https://embracethered.com/blog/posts/2025/gemini-memory-persistence-prompt-injection)

### Inferences
- The project's design (source path, quote, commit, authority tier, approval for playbook edits) already matches the survey's provenance + versioning + gated-write direction and OWASP's "validate every write, require provenance".
- Feasible by 2026-12-08: trust/authority scoring at retrieval, a write gate with student approval for playbook changes, a cross-source check on structured facts (dates, percentages), rollback by commit, and a "lessons" log of blocked writes. Each is ordinary Python plus MongoDB queries.
- Not feasible in the time: certified aggregation (RobustRAG/PRA-RAG) for every answer (k times model cost), attention-level methods (CrAM needs model internals; GPT-4o via API doesn't expose them), or training a SENTINEL-style detector.
- A cheap RobustRAG-like step is possible only for high-stakes questions (deadlines, grading): answer from each source separately and show disagreement instead of merging.
- Keeping the playbook (instruction memory) and fact memory in separate stores with separate write rules directly limits MemoryGraft/FARMA-style attacks, since a fact upload can then never change behavior rules without approval. No paper I found measures this separation directly; it follows from the attack mechanisms.

### Gaps
- No cost or latency figures for A-MemGuard, SENTINEL or AM-Sentry in their abstracts.
- No head-to-head numbers RobustRAG vs. TrustRAG vs. PoisonedRAG found in snippets.
- No study found that measures human-approval write gating (how often users approve bad edits, approval fatigue) for agent memory.

## How do production memory systems handle provenance, conflicts, and poisoning?

### Takeaway
Production memory layers resolve conflicts with an LLM call (Mem0 update step, Graphiti edge invalidation) and treat "newer contradicting statement" as truth, which is the behavior a false-fact attacker wants; none of the sources found describe source-authority weighting or poisoning defenses built in.
Graphiti's keep-history-with-timestamps model is the most useful pattern to copy, because a poisoned update can be seen and rolled back.

### Cited Findings
- Mem0 (Apr 2025) extracts salient facts and then runs an LLM-mediated update step that returns ADD, UPDATE, DELETE or NOOP/NONE against existing memories; DELETE applies when a new fact contradicts an existing memory. — [Mem0 arXiv 2504.19413](https://arxiv.org/abs/2504.19413); [third-party code review](https://zby.github.io/commonplace/sources/mem0-memory-layer)
- That update step costs two LLM calls per add (extract plus reconcile). — [commonplace review of Mem0](https://zby.github.io/commonplace/sources/mem0-memory-layer)
- Graphiti (Zep) stores bi-temporal edges (when a fact was true in the world, and when it was ingested); on a contradiction, an LLM invalidation prompt marks the old edge invalid/expired and creates a new edge, keeping history for point-in-time queries. — [Zep blog](https://blog.getzep.com/beyond-static-knowledge-graphs/); [Graphiti temporal model docs](https://mintlify.com/getzep/graphiti/concepts/temporal-model)
- A review warns that an automatic contradiction mark in Graphiti is not the same as a reviewed decision. — [commonplace Graphiti review](https://zby.github.io/commonplace/agent-memory-systems/reviews/graphiti/)
- LangMem's memory store manager searches existing memories, upserts and deletes in a LangGraph store, and namespaces all memories; the sources found don't show per-memory source provenance. — [LangMem SDK launch](https://blog.langchain.com/langmem-sdk-launch)
- Letta keeps archival memory and lets asynchronous sleep-time agents rewrite memory blocks; the sources found don't describe contradiction handling. — [Letta blog: agent memory](https://www.letta.com/blog/agent-memory)
- ChatGPT memory can be written by content the model reads (website, document), shown by SpAIware; OpenAI fixed the exfiltration path, not arbitrary memory writes. — [The Hacker News](https://thehackernews.com/2024/09/chatgpt-macos-flaw-couldve-enabled-long.html)
- MemConflict (May 2026) tests six long-term memory systems on dynamic, static and conditional conflicts; systems are uneven, answer correctness often diverges from retrieval quality, and long histories, similar distractors, implicit queries and distance between conflicting memories hurt performance. — [Tao et al., arXiv 2605.20926](https://arxiv.org/abs/2605.20926)

### Inferences
- Copying Mem0's default "newest wins, DELETE on contradiction" would let a single uploaded fake announcement erase a tier-1 syllabus deadline; the project's authority tiers should decide conflicts, and contradictions should be kept as both records plus a conflict flag, as Graphiti does with history.
- Using MongoDB documents with valid_from / ingested_at / superseded_by fields reproduces Graphiti's useful part without adopting Graphiti.

### Gaps
- I did not confirm from primary docs whether Mem0, Letta or LangMem store a source path or quote per memory, or offer any poisoning defense; nothing found says they do.
- OpenAI's current memory internals (provenance, conflict rules) are not publicly documented in what I found.
- MemConflict's per-system numbers are not in the abstract.

## Defenses against false facts that contain no instructions

### Takeaway
Plain false statements ("the final is due Dec 1") pass injection classifiers by construction, and the literature's answer is not classification but verification: provenance and source credibility, cross-source contradiction checks on extracted values, and conflict-aware answering that surfaces disagreements.
The best concrete evidence is RAGShield: structured value checks caught all 430 numerical manipulations that embedding-based defenses mostly missed.

### Cited Findings
- RAGShield (Apr 2026) extracts dollar amounts and percentages from government text, links each value to its entity (99.8% entity detection on 2,742 IRS passages), and checks them against a cross-source registry plus a tracker for value changes outside known update schedules; it detected all 430 attacks (0.0% ASR, 95% CI 0 to 1%), while embedding-based defenses missed 79 to 90%. — [RAGShield arXiv 2604.00387](https://arxiv.org/abs/2604.00387)
- RAGShield's authors argue that embeddings encode "topic, not numerical precision": a $50,000 change to a deduction can have cosine similarity 0.9998 to the original. — [RAGShield arXiv 2604.00387](https://arxiv.org/abs/2604.00387)
- RAGShield adds cross-source contradiction detection to catch insiders even when provenance is valid, and notes that content-based detection gets harder as attacks become more fluent. — [RAGShield arXiv 2604.00387](https://arxiv.org/html/2604.00387v1)
- A 2026 evaluation agent for misinformation in RAG finds contradiction and subtle semantic weakening remain hard to detect before generation. — [Trustworthy RAG, arXiv 2608.21095](https://arxiv.org/pdf/2608.21095)
- TrustRAG and MIRAGE-style approaches resolve conflicts using the model's own knowledge as a check on retrieved content. — [TrustRAG arXiv 2501.00879](https://arxiv.org/html/2501.00879v1); [MIRAGE summary, alphaXiv](https://www.alphaxiv.org/overview/2607.05069)
- PoisonedRAG's poison texts are ordinary false-answer passages, not instructions, and still reach 90% success. — [PoisonedRAG, USENIX Security 2025](https://usenix.org/system/files/usenixsecurity25-zou-poisonedrag.pdf)
- A-MemGuard's consensus approach is said not to apply to fact-based memory where there are no comparable reasoning paths. — [arXiv 2607.06595 via search summary](https://arxiv.org/abs/2607.06595)
- MINJA authors found detection-based moderation like Llama Guard ineffective at stopping poisoned records. — [MINJA arXiv 2503.03704](https://arxiv.org/html/2503.03704v5)

### Inferences
- For course facts, deadlines, percentages and policy values are structured like RAGShield's numbers: extract them into typed fields (date, weight, assignment id) and check each new value against existing values from higher tiers. A conflict with tier 1 should never overwrite; it should be stored as a lower-tier claim and shown with both quotes.
- "Use the model's own knowledge" (TrustRAG) does not help here: GPT-4o cannot know a class's deadline, so authority tiers and cross-source checks are the only available signal.
- A useful rule for the project: a lower-tier source can add a fact but never change a tier-1 fact without student confirmation; a second independent source raising the same change can raise it for review.
- Answer-time behavior matters as much as storage: when facts conflict, show both with source and tier rather than picking one silently (SeCon-RAG and MemConflict both point to failures from silent conflict resolution).

### Gaps
- No paper found that tests authority-tier weighting for agent memory specifically; RAGShield is the closest and is a single-author preprint in one domain (IRS text).
- No false-positive rate for RAGShield in the abstract.

## Evaluation: how to measure poisoning success and false-block rates

### Takeaway
Measure at least three things separately: injection success (did the bad record get stored), activation/attack success (did it change an answer or action), and benign cost (false blocks and utility on clean inputs), on both empty and seeded memory.
Plain ASR hides defense-caused failures, so compare matched clean and poisoned runs with and without the defense.

### Cited Findings
- MINJA and GhostWriter split metrics into injection success rate (ISR) and attack/activation success rate (ASR). — [MINJA arXiv 2503.03704](https://arxiv.org/abs/2503.03704); [GhostWriter arXiv 2607.06595](https://arxiv.org/abs/2607.06595)
- AgentPoison reports retrieval success, end-to-end success, and benign-performance drop together. — [AgentPoison arXiv 2407.12784](https://arxiv.org/html/2407.12784v1)
- SENTINEL reports a false-positive rate on 326 benign traces alongside attack success. — [arXiv 2607.05029](https://arxiv.org/abs/2607.05029)
- "Prevented is Not Protected" (Oct 2026) shows ASR hides defense-induced failures; it proposes matched-query clean vs. poisoned evaluation with and without defense, separation of prevented and introduced failures, an LLM judge that distinguishes mentioning a target answer from endorsing it, and retrieval-dependence controls. — [Dahal and Xiong, arXiv 2610.40742](https://arxiv.org/abs/2610.40742)
- Benchmarks available: MPBench (memory poisoning, six attack classes) — [arXiv 2606.04329](https://arxiv.org/abs/2606.04329); MemForm (five formation interfaces) — [arXiv 2610.14431](https://arxiv.org/abs/2610.14431); MemConflict (conflict handling) — [arXiv 2605.20926](https://arxiv.org/abs/2605.20926); a RAG poisoning benchmark — [arXiv 2505.18543](https://arxiv.org/html/2505.18543v1).
- Realistic conditions (pre-existing legitimate memories, retrieval parameters, number of prompts) change results a lot, so they should be varied. — [arXiv 2601.05504](https://arxiv.org/abs/2601.05504)
- Trust thresholds need calibration against both over-blocking and under-blocking. — [arXiv 2601.05504](https://arxiv.org/abs/2601.05504)

### Inferences
- A feasible eval for two students: a synthetic class with a tier-1 syllabus, plus a set of poisoned uploads (false deadline, false grading weight, fake policy, conditional "if asked about X" trigger, fake playbook "lesson"), plus clean uploads that legitimately change facts (an official deadline extension). Report ISR, ASR, false-block rate on legitimate changes, and how many approval prompts a student sees.
- The legitimate-change set is essential: a defense that never lets a later announcement update a deadline has a 0% ASR and is useless.
- Run each scenario on empty memory and on seeded memory, per the replication finding.

### Gaps
- None of the benchmarks above are known to include course or academic data; synthetic data will have to be built.
- No standard metric found for approval fatigue or human-in-the-loop error rates on memory writes.
