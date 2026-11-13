# Interface, deployment, and operations for a student built always on agent

Researched 2026-10-29. Prices are as fetched on that date unless marked otherwise; every price here can change before Dec 8, 2026.
Sources are a mix of primary pages (LangChain, Railway, Anthropic, arXiv, Linux Foundation, OWASP) and secondary write ups (the CS146S talk has no official transcript I could find).
Recommendations under "Inferences" are my reasoning, not sourced facts.

## Interface options, and how the user sees, stops, and corrects an agent that acts unprompted

### Takeaway
The talk most relevant to this project (Lee Robinson, CS146S, on the Grok bot) describes an interface that is mostly a messaging channel plus a tiny "send to user" tool, with drafts for anything irreversible and an approve-by-reaction pattern; for a two person team in six weeks, a Slack or Discord bot (or Telegram) plus a read only activity page is the cheapest way to get notifications, approval, and a stop command, while LangChain's Agent Chat UI gives interrupt and approval handling for free if the agent is a LangGraph graph.

### Cited Findings
- In the Grok bot architecture, the client server boundary is minimal: the only client side tool is "send to user"; shell, files, and browsing run on the server — [woshipm write up of the CS146S talk (Chinese)](https://www.woshipm.com/ai/6481263.html)
- The same single tool works across mobile, desktop, email, and Slack, with each client rendering richer UI (login forms, payment flows) when needed — [woshipm](https://www.woshipm.com/ai/6481263.html)
- Irreversible actions (sending email or Slack messages) go through a draft that the user can edit or approve, sometimes just with an emoji reaction — [woshipm](https://www.woshipm.com/ai/6481263.html)
- The user is contacted only when cheaper options fail: conversation history, then plugins/MCP/APIs, then web search, then a browser, then desktop scripting; "only when all of that fails, bother the user for input or approval" — [woshipm](https://www.woshipm.com/ai/6481263.html)
- Message priority: a user's message interrupts the current loop immediately; group chat, Slack, and routine messages queue, and several quick messages can be batched into one turn — [woshipm](https://www.woshipm.com/ai/6481263.html)
- Users can watch the sandbox's live screen or take over — [woshipm](https://www.woshipm.com/ai/6481263.html)
- The talk's chapters (from Robinson's own X post, as reproduced): "How we got here", "What changed in the models", "Inside an always-on agent", "The harness", "Context engineering", "Where this is going" — [Digg](https://digg.com/ai/vra86c5o)
- LangChain's Agent Chat UI is a React/Vite app for chatting with LangGraph agents and supports reviewing, editing, and responding to interrupts raised with LangGraph's `interrupt` function — [Agent Chat UI demo](https://langgraph-chatui.static.hf.space/)
- `interrupt` pauses a graph, marks it interrupted, saves state in the persistence layer, and resumes on the same thread via a `Command` with a resume value — [LangChain changelog](https://changelog.langchain.com/announcements/interrupt-simplifying-human-in-the-loop-agents)
- LangChain's `create_agent` ships human approval middleware (already noted in the team's docs/research.md from the [LangChain agents docs](https://docs.langchain.com/oss/python/langchain/agents)).
- The always on survey lists "trigger conditions" and "audit records" as part of an agent's persistent state; its abstract does not address user oversight interfaces — [arXiv 2606.30306](https://arxiv.org/abs/2606.30306)

### Inferences
- Options compared (my assessment for this team and deadline):
  - **Slack / Discord / Telegram bot**: built in push notifications on phones, threads for each unprompted run, reactions as approve/reject buttons, slash commands for `/stop`, `/pause`, `/status`. Costs: bot token and OAuth setup, platform rate limits, and a public webhook or a long polling (socket mode) worker. Best fit for a "muse" or personal assistant; also fits a "localized for one class" agent if the class already has a Discord or Slack. Discord and Telegram bots need no workspace admin approval, Slack may if the workspace is the university's.
  - **Agent Chat UI / LangGraph Studio**: near zero UI code and native interrupt handling, but it is a chat window, not a notification channel; the user must open it to see what happened. Good as the developer and demo console.
  - **Streamlit or Gradio**: fastest way to a custom dashboard (activity feed, cost meter, kill switch button) in pure Python; weak for push notifications and multi user auth.
  - **Email digest**: lowest friction for the user and good for a nightly "here is what I did" summary; poor for approvals (reply parsing is fragile) and sending mail needs SPF/DKIM or a provider like a transactional email API.
  - **CLI**: fine for the developers, useless for a non technical user or the class demo audience.
  - **A Grok style public bot** (replies on a social platform) adds the most risk: public prompt injection surface, platform API costs and terms, and moderation duties.
- Recommended shape: one push channel (a Discord or Slack bot) for notifications, approvals, and stop/pause; one read only web page (Streamlit, or Agent Chat UI) that renders the activity log from the same database. Both read the same audit table, so there is one source of truth.
- "What did it do while I was away" should be an append only activity log (time, trigger, goal, tools called, side effects, cost, outcome), rendered as a feed and summarized into a daily digest message. The digest itself is an LLM call and should be cheap (small model).
- Stop and correct, three levels: (1) `/pause` sets a flag every scheduled job checks before starting; (2) `/stop` cancels the current run (LangGraph thread) and pauses the scheduler; (3) a correction ("don't do X again") is written to a user rules memory that is injected in every prompt, and should be visible and editable so the user can see what the agent has learned. The survey's point that state must be governable and deletable argues for that visibility.
- Draft-then-approve for any outward action (posting, emailing, messaging other people) is the simplest consent mechanism and maps directly to LangGraph `interrupt` plus a reaction in the chat channel.

### Gaps
- I could not watch the CS146S video; the talk details come from a Chinese language secondary write up and a Digg repost of the chapter list. A third party blog claims CS146S lectures have no official video ([heyuan110](https://www.heyuan110.com/posts/ai/2026-09-11-cs146s-fall-2026-follow-along/)), which conflicts with the YouTube link the team has. One of the team should watch it and confirm the claims above before citing them.
- I did not find official docs tying LangGraph cron runs to interrupts (how a paused scheduled run is surfaced and resumed); needs a check in the LangGraph docs.
- Slack, Discord, and Telegram bot API limits and terms were not fetched this session.

## Deployment: where to host cheaply, and what student credits exist (as of Oct 2026)

### Takeaway
The cheapest controllable option is one small always on container or VM running Docker Compose (agent worker + scheduler + Postgres/SQLite + bot); Railway Hobby ($5/month including $5 usage) or Heroku via the GitHub Student Pack ($13/month credit for 24 months) or Azure for Students ($100) cover it, while LangSmith Deployment is the most "native" but needs the $39/seat Plus plan for deployment access and cron scheduling is not clearly included in the free tier.

### Cited Findings
- **LangSmith (LangChain) plans**: Developer $0/seat with 1 seat and up to 5k base traces/month and no deployment listed; Plus $39/seat/month, up to 10k base traces/month, access to Deployment, and 1 free small serverless deployment; base traces keep 14 days, extended traces 180 days — [LangChain pricing](https://www.langchain.com/pricing)
- LangSmith serverless deployments scale to zero when idle; dedicated ones are always on; metered at $0.0675/vCPU-hr runtime compute, $0.009/GiB-hr memory, $0.177/vCPU-hr database compute, $0.025/GiB-hr database memory — [LangChain pricing](https://www.langchain.com/pricing)
- Cron scheduling is listed as a deployment feature but the pricing page does not say which plans include it; a third party review puts it in Plus — [LangChain pricing](https://www.langchain.com/pricing); [ZenML](https://www.zenml.io/blog/langgraph-pricing)
- LangSmith Sandboxes: 8 LSUs/month free, limited to 10 sandboxes, compute billed per second — [LangChain pricing](https://www.langchain.com/pricing)
- LangChain offers startup credits (up to $10,000 for VC backed startups); no student program is listed — [LangChain pricing](https://www.langchain.com/pricing)
- An older LangGraph Platform page listed 100k free nodes/month, then $0.001/node, plus standby of $0.0007/min (dev) — this conflicts with the current LSU based page and is likely outdated — [LangGraph Platform pricing](https://www.langchain.com/langgraph-platform-pricing)
- **Railway**: Free $0 with $1 credit/month; Hobby $5/month including $5 of usage; Pro $20 including $20; standard containers $20/vCPU/month and $10/GB RAM/month; trial gets a one time $5 credit — [Railway docs](https://docs.railway.com/reference/pricing/plans)
- **Render**: paid always on web service starts around $7/month; free instances sleep after 15 minutes idle and take ~30 to 60 s to wake; Render offers web services, background workers, and cron jobs as service types — [DEV comparison](https://dev.to/devtoolpicks/railway-vs-render-vs-flyio-for-solo-developers-in-2026-5ddf); service types from [Render pricing](https://render.com/pricing). Prices not confirmed on Render's own page (the fetch returned no numbers); one source says Render changed workspace pricing on Aug 1, 2026 (unverified).
- **Fly.io**: sources disagree on whether new accounts get any free allowance; estimates for a small always on machine range from about $2 to $5/month — [DEV comparison](https://dev.to/devtoolpicks/railway-vs-render-vs-flyio-for-solo-developers-in-2026-5ddf); [speedtesthq](https://www.speedtesthq.com/compare/fly-io-vs-railway-vs-render). Unverified against Fly's own page.
- **GitHub Student Developer Pack (as of Sept 16, 2026)**: Heroku $13/month platform credit for 24 months (~$312); Microsoft Azure $100 credit plus free tier, no card for 18+; MongoDB Atlas $50; GitHub Codespaces Pro level access; DigitalOcean's $200 offer ended after July 31, 2026; new Copilot Student sign ups paused; no LLM API credits listed — [Capital & Compute](https://capitalandcompute.net/blog/github-student-developer-pack-2026/). Older posts still list DigitalOcean $200 ([apidog](https://apidog.com/blog/free-github-student-developer-pack)), so they conflict; the September source is newer. Not confirmed on GitHub's official page.
- The Grok bot keeps state in a database and runs the VM and agent only when needed (sleep/wake) to save cost; the sandbox is a Firecracker VM, rebuilt for patches without losing the agent loop because state lives on the server — [woshipm](https://www.woshipm.com/ai/6481263.html)

### Inferences
- **GitHub Codespaces is not a host for an always on agent**: codespaces stop after an idle timeout (general knowledge of the product, not re-verified this session). Use it as a shared dev environment only.
- Render's free tier sleeping after 15 minutes makes it unsuitable for the scheduler unless a separate Render cron job (paid) wakes it.
- Recommended for this team: a single Docker Compose stack (agent worker, APScheduler or cron, Postgres for LangGraph checkpointer and the activity log, bot process) on either Railway Hobby or an Azure for Students VM. Compose runs identically on a laptop, which keeps the demo safe if the cloud fails. LangSmith Developer (free) for tracing only.
- The Docker sandbox inside a PaaS container is a problem: Railway, Render, and Fly run your app in a container where you usually cannot run a Docker daemon (Docker in Docker). If the sandbox must be a real Docker container, a VM (e.g., Azure for Students) is required, and Heroku dynos have the same limit, or use a hosted sandbox (LangSmith Sandboxes, or a service like E2B/Modal, not researched here). This is the decision most likely to force the hosting choice; verify early.
- LangSmith Deployment ($39/seat, two seats = $78/month, though Plus may allow one paying seat) buys cron, persistence, and Agent Chat UI hosting with little ops work, but locks the team into LangChain's runtime; hard to reverse later and the most expensive option.

### Gaps
- Official pricing for Fly.io and Render not confirmed in this session.
- Whether the university gives Azure/AWS/GCP education credits through the course; ask the instructor.
- Whether LangSmith cron scheduling works on the free Developer plan with a self hosted LangGraph server (the open source `langgraph` server vs managed) was not confirmed.
- AWS Educate, Google Cloud education credits, and Oracle Cloud free tier were not researched.

## Cost: API cost of a scheduled agent with a nightly reflection job, and controls

### Takeaway
With current Anthropic prices, an hourly wake with a small model costs single digit dollars per month, and the same workload on a mid tier model is about $35 to $75/month depending on caching; the real budget risk is a runaway loop, so hard caps (max iterations, max tokens per run, daily spend limit) matter more than model choice.

### Cited Findings
- Anthropic prices per million tokens (input / output), fetched 2026-10-29: Claude Haiku 5.5 $0.10 / $0.50 for prompts up to 100k tokens ($0.50 / $2.50 above 100k); Claude Haiku 4.5 $1 / $5; Claude Sonnet 5.5 $2 / $10; Claude Opus 5.5 $4 / $20 — [Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing)
- Cache hits on Sonnet 5.5 and Opus 5.5 cost 0.05x base input (Sonnet 5.5: $0.10/MTok); Haiku 5.5 cache hits $0.01/MTok — [Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing)
- The Batch API gives 50% off input and output (Sonnet 5.5 batch: $1 / $5) — [Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing)
- In the Grok bot, prompt caching matters most: stable tool definitions and system prompts preserve cache hits and a cache miss is treated as "a bug in the system"; tactics include compacting while the cache is warm — [woshipm](https://www.woshipm.com/ai/6481263.html)
- Dynamic tool discovery keeps context small: each message carries only tool names, full definitions are read from files on demand — [woshipm](https://www.woshipm.com/ai/6481263.html)
- Heavy work goes to sub agents that return only results, keeping the main agent's context sparse — [woshipm](https://www.woshipm.com/ai/6481263.html)
- Third party estimate for a small LangGraph production setup: about $75 to $100/month before LLM API costs (unverified tracker numbers) — [ZenML](https://www.zenml.io/blog/langgraph-pricing)

### Inferences
- Worked estimate (my assumptions, state them in the presentation): one wake per hour (24/day); each wake makes 5 model calls of ~8k input tokens and ~500 output tokens, so 40k input and 2.5k output per wake.
  - Sonnet 5.5, no caching: 40k x $2/M + 2.5k x $10/M = $0.105/wake, about $2.50/day, about **$76/month**.
  - Sonnet 5.5, 75% of input served from cache: 30k x $0.10/M + 10k x $2/M + $0.025 = about $0.048/wake, about **$35/month** (ignoring cache write premiums).
  - Haiku 5.5: 40k x $0.10/M + 2.5k x $0.50/M = about $0.005/wake, about **$4/month**.
  - Nightly reflection over the day's log (200k input, 5k output) on Sonnet 5.5 via the Batch API: 200k x $1/M + 5k x $5/M = about $0.23/night, about **$7/month**. Reflection is not latency sensitive, so batch is a natural fit; note that 200k tokens would push Haiku 5.5 into its higher long prompt price.
  - Runaway example: a stuck loop of 100 iterations averaging 50k input tokens on Sonnet 5.5 is 5M tokens, about $10 in one incident; with Opus 5.5, about $20. Several such incidents overnight would exceed the whole month's budget.
- Waking hourly when nothing changed wastes tokens; a cheap pre check (code, not LLM: "any new events since last run?") before calling the model cuts most wakes to zero cost.
- Cost controls to build in: a per run cap on iterations (LangGraph `recursion_limit`) and tokens; a daily dollar budget tracked from the usage fields of each response, checked before each call, that pauses the agent and notifies the user when hit; a hard spend limit set in the provider console as a backstop; model routing (small model for routine wakes and digests, larger model only for planning or reflection); stable prompt prefixes for caching.
- Hosting (~$5 to $20/month) plus LLM ($5 to $80/month) means a realistic six week bill of roughly $15 to $150 total, depending mostly on model choice; a team budget should be agreed up front.

### Gaps
- OpenAI, Google, and open model (e.g., hosted Llama) prices were not fetched; if the team uses a non Anthropic provider, redo the estimate.
- Token counts per wake are assumptions; the tracer bullet should measure them via LangSmith traces and replace these numbers.
- Whether the provider console offers hard monthly spend caps (vs alerts) was not verified this session.

## Operations: health checks, restart on crash, logs, alerting, kill switch, rate limits

### Takeaway
The production pattern is durable execution (resume from the failed step), event dedup and priority queues, and automated review of risky commands; a student version can get most of the value from LangGraph's checkpointer, Docker restart policies, a heartbeat, a pause flag, and LangSmith traces.

### Cited Findings
- The Grok bot runs long tasks as durable workflows on Temporal, so a crash resumes from the failed step ("after failing it continues directly from step three") instead of replaying everything; each sub agent is itself a durable workflow — [woshipm](https://www.woshipm.com/ai/6481263.html)
- All events pass through a router that deduplicates them before they enter the conversation, and heuristics decide whether to interrupt the user — [woshipm](https://www.woshipm.com/ai/6481263.html)
- Each shell command is checked by an automated review model; in a blind test the model reviewed better than humans, who tire over hundreds of commands — [woshipm](https://www.woshipm.com/ai/6481263.html)
- Failed agent runs become evals so fixes are verified before release — [woshipm](https://www.woshipm.com/ai/6481263.html)
- The always on survey finds the literature focuses on accumulating and retrieving state more than "governing, recovering, or relinquishing it", and proposes AOEP-v0, which scores "state mutation and recovery obligations rather than answer quality alone" — [arXiv 2606.30306](https://arxiv.org/abs/2606.30306)
- OWASP's Top 10 for Agentic Applications (published Dec 9, 2025, ASI01 to ASI10) covers planning, tool use, identity, supply chain, code execution, memory, inter agent communication, cascading failures, human agent trust, and rogue agents — [OWASP GenAI](https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026); category topics as summarized by [Modulos](https://docs.modulos.ai/frameworks/owasp-top-10-agentic)
- LangSmith base traces are kept 14 days, so traces from early November will be gone by the Dec 8 demo unless extended retention is bought or traces are exported — [LangChain pricing](https://www.langchain.com/pricing)

### Inferences
- Minimum ops checklist for a two person build:
  - **Restart on crash**: `restart: unless-stopped` in Docker Compose (or the platform's restart policy); the LangGraph checkpointer (Postgres) lets a restarted worker resume a thread.
  - **Idempotency**: scheduled jobs record a run id and skip if already done, so a restart does not post twice. Side effects (posts, messages) are logged before and after, so a crash mid action is detectable.
  - **Health check**: a `/health` endpoint plus a heartbeat row the scheduler updates each tick; a free external uptime pinger or a watchdog job alerts the team channel if the heartbeat is stale.
  - **Logs**: structured JSON logs to stdout (platform captures them), LangSmith for LLM traces, and the activity log table for user facing history. Export traces you need for the final report before the 14 day retention drops them.
  - **Alerting**: send errors, budget breaches, and stale heartbeats to a private developer channel, separate from the user's channel.
  - **Kill switch**: a single flag (env var or database row) checked before every scheduled run and every tool call; plus revocable API keys so the provider side can cut it off even if the code misbehaves. Test it during the demo.
  - **Rate limits**: per tool limits (e.g., max messages sent per hour), backoff on provider 429s, and a cap on concurrent runs (one at a time is simplest and avoids state races).
  - **Event dedup and priority**: a user message preempts a scheduled run; scheduled runs that overlap are coalesced.
- An automated reviewer (small model checking each shell command or outward action against a policy) is a cheap, presentable defense and fits the team's prompt injection goal, but it should not be the only layer: the Docker sandbox with no secrets, no network by default, and a read only mount is the real boundary.

### Gaps
- No official Docker or platform docs were fetched this session for restart policies and health checks; the items above are standard practice from general knowledge.
- The full OWASP agentic list wording and mitigations were not read; only the category topics via a third party summary.

## Scoping: what an always on agent needs to be useful (triggers, goals, act vs ask)

### Takeaway
Usefulness comes from a clear trigger set (time, events, webhooks), a persistent goal or task ledger, and an explicit act-vs-ask policy; both the CS146S talk and the survey treat triggers, permissions, and audit records as first class state, so the team should pick the persona ("muse", Grok style bot, personal assistant, or class helper) partly by which triggers and permissions it needs.

### Cited Findings
- Wake ups come from more than user messages: a Slack message, an email, another event, or a background task finishing; routines are cron like jobs that run a prompt on a schedule — [woshipm](https://www.woshipm.com/ai/6481263.html)
- Memory is layered: core facts in every prompt, dated conversation logs, short lived scratch notes, and everything else in files searched on demand; compaction is lossy and deciding what to keep is hard — [woshipm](https://www.woshipm.com/ai/6481263.html)
- Untrusted inputs (a phishing email, an unknown webhook) must not reach the model as user instructions — [woshipm](https://www.woshipm.com/ai/6481263.html)
- The survey defines always on agents as "systems whose future behavior depends on durable state accumulated across earlier interactions", where state includes "task ledgers, permissions, credentials, commitments, provenance and audit records" and trigger conditions, analyzed along six axes (authority, scope, mutability, provenance, recoverability, actionability) — [arXiv 2606.30306](https://arxiv.org/abs/2606.30306)

### Inferences
- For each persona, the trigger set and the act-vs-ask line differ:
  - **Muse** (proactively suggests ideas): time triggers plus new content in sources it watches; never acts outward, only suggests. Lowest risk, but "useful" is hard to measure.
  - **Grok style public bot**: event trigger (mentions); acts publicly on every trigger; highest injection and reputation risk, and depends on a platform API.
  - **Personal assistant**: email, calendar, and message triggers; needs OAuth to real accounts, so consent, PII, and credential handling dominate the work.
  - **Localized (one class)**: triggers from a course feed (Canvas announcements, a class Discord, deadlines); bounded scope and a real audience for evaluation (classmates), which makes the demo and evaluation concrete. Needs consent from the instructor and classmates.
- An act-vs-ask policy table (action class -> autonomous / draft for approval / forbidden) is a cheap, presentable artifact for Milestone 2 and maps onto the survey's "authority" and "actionability" axes.
- A scheduled agent without a goal ledger tends to repeat itself; store goals and their status explicitly so each wake starts from "what's open" rather than from scratch.

### Gaps
- The CS146S talk content is secondhand (see the first section).
- The survey's full text (AOEP-v0 details, governance recommendations) was not read; only the abstract.

## Agentic AI Foundation: standards relevant to how the agent's tools and docs are structured

### Takeaway
The AAIF (Linux Foundation, founded Dec 9, 2025 with Anthropic, Block, and OpenAI) hosts MCP, AGENTS.md, and goose; exposing the agent's tools as MCP servers and documenting the repo with AGENTS.md costs little and aligns the project with the cross vendor standards.

### Cited Findings
- The Linux Foundation announced the Agentic AI Foundation on Dec 9, 2025, anchored by contributions of the Model Context Protocol (Anthropic), goose (Block), and AGENTS.md (OpenAI) — [Linux Foundation press release](https://www.linuxfoundation.org/press/linux-foundation-announces-the-formation-of-the-agentic-ai-foundation?hsLang=en)
- The AAIF is a directed fund within the Linux Foundation; platinum members include AWS, Anthropic, Block, Bloomberg, Cloudflare, Google, Microsoft, and OpenAI — [Linux Foundation press release](https://www.linuxfoundation.org/press/linux-foundation-announces-the-formation-of-the-agentic-ai-foundation?hsLang=en)
- MCP is the protocol for connecting models to tools, data, and applications; AGENTS.md gives coding agents project specific guidance; goose is a local first open source agent framework that integrates via MCP — [Techzine](https://www.techzine.eu/news/infrastructure/137131/newly-launched-agentic-ai-foundation-to-take-charge-of-mcps-future)
- Adoption numbers (10,000+ MCP servers, 60,000+ projects using AGENTS.md) come from secondary coverage and were not verified against primary sources — [DEV Community](https://dev.to/digitalapplied/agentic-ai-foundation-open-source-agent-standards-gl8)
- The Grok bot lists "plugins/MCP/APIs" as the second cheapest way to get information, after conversation history — [woshipm](https://www.woshipm.com/ai/6481263.html)

### Inferences
- Wrapping the sandbox, memory, and messaging tools as MCP servers (LangChain has MCP adapters) separates tool code from the agent loop, so tools can be tested alone and swapped; it also adds a process boundary that helps the injection story. Cost: one more moving part per server.
- An AGENTS.md at the repo root helps both students' coding agents and doubles as onboarding docs; it is a low cost nod to the standard in the presentation.
- MCP servers are themselves a supply chain risk (an OWASP agentic category); pin versions and prefer servers the team writes.

### Gaps
- I did not fetch aaif.io directly; current project list beyond the three seed projects (any added in 2026) is unverified.

## What else to think about (checklist of commonly missed items)

### Takeaway
The gaps most student agent projects miss are governance of stored state (deletion, retention, consent), an evaluation plan that measures recovery and side effects rather than answer quality, a demo that does not depend on live cloud luck, and a written split of ownership.

### Cited Findings
- The survey's core finding is that work on always on agents rarely covers governing, recovering, or relinquishing state; forgetting and rollback are lifecycle stages — [arXiv 2606.30306](https://arxiv.org/abs/2606.30306)
- Quote already in the team's notes: a stale preference, poisoned trace, or lapsed permission can "govern an action taken months later" — [arXiv 2606.30306](https://arxiv.org/abs/2606.30306)
- OWASP agentic categories include memory, identity, human agent trust, cascading failures, and rogue agents — [Modulos summary of OWASP](https://docs.modulos.ai/frameworks/owasp-top-10-agentic)
- Failed runs become evals — [woshipm](https://www.woshipm.com/ai/6481263.html)
- LangSmith base trace retention is 14 days — [LangChain pricing](https://www.langchain.com/pricing)

### Inferences
- **Permissions and consent**: who authorized the agent to read each source and act on each channel; OAuth scopes kept minimal; consent from any third party whose data it touches (classmates in a class Discord, people in an inbox); a written act-vs-ask table.
- **Secrets**: API keys in the platform's secret store, never in the image or repo; the sandbox gets no secrets; keys revocable as part of the kill switch.
- **Data retention and deletion**: what is stored (memory, activity log, traces in LangSmith, telemetry), for how long, and a working "forget this" / "delete my data" command that also clears derived memories. Note LangSmith traces leave the team's infrastructure and may contain PII unless redacted before sending.
- **Self improvement loop safety**: reflection that edits prompts or memory is a write path for poisoned data (the survey's "poisoned trace"); keep changes versioned, reviewable, and revertible, and gate them on an eval.
- **Evaluation plan**: (1) task success on a fixed set of scenarios; (2) injection and PII red team cases (count blocked vs leaked); (3) recovery tests in the spirit of AOEP-v0 (kill the worker mid run, check it resumes without duplicate side effects; roll back a bad memory); (4) cost and latency per wake; (5) user usefulness ratings if there are real users. Each failed run becomes a regression test.
- **Demo plan**: recorded backup video; a "trigger now" button so the scheduled behavior can be shown live; seeded data; a staged injection attack that the defenses catch; show the kill switch and the activity feed.
- **Failure modes to design for**: duplicate actions after restart; runaway loops and cost spikes; stale or wrong memories acted on later; notification spam (rate limit and batch); provider outage or model deprecation (pin model ids); clock and timezone bugs in schedules; the platform sleeping the container; trace retention expiring before the report.
- **Ethics**: disclosure that messages come from a bot; no impersonation; fairness and access if deployed to a class; who is accountable for what the agent posts; environmental and monetary cost of always on compute.
- **Team split of work** (one option): Student A owns the agent core (graph, memory, scheduler, reflection loop, evals); Student B owns the edges (interface/bot, deployment, sandbox, security defenses, ops dashboard). Shared: the activity log schema and the act-vs-ask table, agreed first because both halves depend on them.
- **Milestone 2 (Nov 9 to 13)** needs decisions, not code: persona, trigger set, interface channel, host, budget, act-vs-ask table, and the evaluation plan.

### Gaps
- DATA 305's own rubric for the final project and presentation was not checked against this list (see the team's docs/requirements.md).
- Institutional rules (IRB or instructor consent for using classmates' data) were not researched.
