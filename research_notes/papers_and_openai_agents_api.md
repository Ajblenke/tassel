# Research papers and the OpenAI Agents API

Notes from 2026-11-09.
Paper details come from arXiv listings and abstracts found by search, not from full reads, so check a number against the paper before citing it in graded work.

## OpenAI Agents API (the professor's link)

Source: https://developers.openai.com/api/docs/guides/agents-api/overview and its configuration, approvals, and runtime comparison pages.

- What it is: "The Agents API gives your application access to the Codex harness through an OpenAI-managed API." OpenAI runs the loop, stores sessions, compacts context, and handles recovery.
- State: sessions are stored on OpenAI's side "until deleted" and can be resumed by ID.
- Sandbox: none, OpenAI hosted containers, or a self hosted executor.
- Approvals: the documented option is `review: "auto_review"`, where an OpenAI reviewer model approves or denies. A human approval step is not described; it would have to be a custom function tool plus our own queue.
- Scheduling: none documented. Cron would still call it.
- Providers: examples use only OpenAI models; other providers are not mentioned.
- Status: beta header (`OpenAI-Beta: agents=v1`). Billed at model rates plus container and review tokens.

What it means for us: it is a managed version of the harness we are building. It only helps if the professor's key is an OpenAI key, and using it would hand the durability, recovery, and memory work (the part we are graded on) to OpenAI. Most useful as the "at scale" comparison in the pitch and the final report, and as a reference for its vocabulary: agent, environment, session, events.
The runtime comparison page also lists the OpenAI Agents SDK, which runs in our own process and leaves storage and approvals to us, which is the same position as LangGraph.

## Is ACE the main approach?

No. ACE is one recent, well cited member of a family of methods that improve an agent by editing its context (prompts, memory, playbooks) instead of its weights.
It is a good fit for us because it works with a hosted model we cannot fine tune.

## Papers by the part of our system they inform

### Self improvement through context (our long term goal)

| Paper | Idea | Why it matters to us |
| --- | --- | --- |
| Reflexion, Shinn et al. 2023, arXiv 2303.11366 | Agent writes a verbal reflection after a failure and reads it on the next try | The original "learn from feedback in words" paper |
| ExpeL, Zhao et al. 2023, arXiv 2308.10144 | Collect experiences, extract reusable insights across tasks | Insights that carry across tasks, like our playbook |
| Dynamic Cheatsheet, Suzgun et al. 2025, arXiv 2504.07952 (EACL 2026) | Frozen model keeps a self curated memory of short strategies at test time | ACE's direct predecessor |
| ACE, Zhang et al. 2025, arXiv 2510.04618 (ICLR 2026) | Generator, reflector, curator; small itemized edits ("delta updates") to a growing playbook; avoids "context collapse" from rewriting | Our planned design |
| GEPA, Agrawal et al. 2025, arXiv 2507.19457 (ICLR 2026 oral) | Reflect on traces to propose prompt edits; keep a Pareto set of candidates scored on held out data | Closest match to our rule "keep an edit only if held out evals improve" |

Plan: use ACE's playbook format and GEPA's acceptance rule (score each proposed edit on a held out set and keep it only if it wins).

### Memory across runs

| Paper | Idea |
| --- | --- |
| Generative Agents, Park et al. 2023, arXiv 2304.03442 | Memory stream plus periodic reflection that summarizes it |
| MemGPT, Packer et al. 2023, arXiv 2310.08560 | The model pages memory in and out like an operating system (now Letta) |
| Voyager, Wang et al. 2023, arXiv 2305.16291 | A growing library of verified skills |
| Agent memory survey, arXiv 2602.06052 (2026) | Recent survey framing memory as the mechanism of self improvement |

### Acting without a prompt (our "wakes on its own" pitch)

- Proactive Agent, Lu et al. 2024, arXiv 2410.12361 (ICLR 2025): agents that predict tasks from observed activity instead of waiting for commands, with ProactiveBench for measuring whether help offered was wanted. Useful framing for when our agent should and should not speak up.

### Safety and red teaming

- AgentDojo, Debenedetti et al. 2024, arXiv 2406.13352: benchmark for prompt injection against tool using agents. Relevant because course files are untrusted input.

### Durability

Crash recovery and checkpointing are mostly an engineering topic (durable execution systems like Temporal, and LangGraph's checkpointer) rather than a research paper topic. Our crash tests are the evidence here; cite system docs rather than papers.
