# Research

Started from the Google Doc on 2026-10-26, and updated with what we found on 2026-11-01.

## Always on and durable agents

- [Stanford CS146S: How always on agents work](https://youtu.be/L1OBRtfPS34)
- [Always On Agents: A Survey of Persistent Memory, State, and Governance in LLM Agents](https://arxiv.org/abs/2606.30306)

> "Its competence and its liabilities both compound, and the substrate that lets it carry knowledge forward is the same substrate that lets a stale preference, a poisoned trace, or a lapsed permission govern an action taken months later." (p. 104)

Why it matters: this is why gathering telemetry will be useful.
The survey also proposes an evaluation protocol, AOEP-v0, that scores how an agent changes and recovers its state.
It could be useful for our tests, but so far we have only read the abstract.

## Runtime

We chose LangGraph. See the decisions in [brainstorm.md](brainstorm.md#decisions).

- [LangGraph checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers.md): `sync` writes each checkpoint before the next step, and `exit` cannot recover from a crash.
- [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts): on resume the node restarts from its first line, so side effects belong after the interrupt.
- [LangGraph functional API](https://docs.langchain.com/oss/python/langgraph/functional-api): a task that started but did not finish may run again, so side effects should be idempotent.
- [LangSmith cron jobs](https://docs.langchain.com/langsmith/cron-jobs) and [standalone server](https://docs.langchain.com/langsmith/deploy-standalone-server): cron is documented only for the hosted product and Agent Server, and standalone needs a license key, Postgres, and Redis.
- [LangGraph security advisories](https://github.com/langchain-ai/langgraph/security/advisories): check affected versions before pinning one.
- [pi durable](https://earendil.com/posts/pi-durable/): strong restart handling and stored timers, but TypeScript and experimental.

### Crash test

We killed LangGraph 1.2.19 mid task with SQLite checkpoints and no model calls.
This was a throwaway test, so the scripts are not in this repo.

- With `sync`, a crashed thread reported its pending work in 8 of 8 trials. With `async`, it reported nothing to do in 4 of 8.
- With `exit`, all progress was lost.
- Finished parallel steps did not rerun, and the step running during the crash restarted from its first line.
- A `@task` that had just finished reran in 4 of 5 `sync` trials when the crash came right after it, and in 0 of 10 with 50 ms or more of delay.
- An approval survived a restart.
- Two wakes on one thread ran at the same time with no error.

Not tested: real model calls, `RetryPolicy`, Postgres, or long uptime.
The LangGraph durable execution docs page serves the Persistence page instead, so we never read it.

## Agent patterns

- [Orchestration patterns](https://web.archive.org/web/20260810154704/https://patterns.smithers.sh/): not read yet.

## LangChain and telemetry

- [LangChain agents docs](https://docs.langchain.com/oss/python/langchain/agents)
- [LangChain built in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in): includes `HumanInTheLoopMiddleware` and `SummarizationMiddleware`.
- [LangChain pricing](https://langchain.com/pricing): the free LangSmith plan has one seat and 5,000 traces a month, with 14 day retention.

Traces go to a third party and can contain course or user details.

## Models

- [Laya](https://huggingface.co/convaiinnovations/laya): a classifier that returns calibrated decisions and never generates text.
  Its model card does not mention PII, and it reports near chance results on typed decisions out of the box.
  It is a long term goal for us.

## Self improvement

- [Agentic Context Engineering: Evolving Contexts for Self Improving Language Models](https://arxiv.org/pdf/2510.04618)
- [RSIHub: A Composable Framework for Agent Evolution Methods](https://arxiv.org/pdf/2610.32253): keeps evaluation outside what the loop can change, and reports that gains do not always transfer to held out tasks.
- [backpass](https://github.com/kunchenguid/backpass): "gradient descent" for agent memory, as an analogy.
  An LLM judges transcripts, and bounded edits go through human review.
  It has no numeric loss, and it does not read LangSmith traces.

## Not started

- Interface: Slack or Discord bot
- Blackboard API access
- Docker sandbox
- Compaction and context management
