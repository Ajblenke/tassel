# OpenClaw and Hermes Agent: what to borrow

Code studies run on 2026-11-08 from read-only shallow clones: OpenClaw at commit 621ea22 (v2026.11.1) and Hermes Agent at commit 30fc311.
Paths are relative to each repo's root.
Claims come from the code and the repos' own docs, read through a research agent, so spot check a path before citing it in graded work.

## Verdict

Build on neither; borrow designs from both.
Both are far too large to fork by Dec 8 (OpenClaw about 4.5M lines of TypeScript, Hermes about 1M lines of Python), neither uses LangGraph, and building on either would hide the design work the course grades.

## Correcting the "pi" assumption

- Hermes does not use pi to stay online. It borrowed pi's RPC idea and copied some fixes; running pi as a sub agent is only an open feature request (issue #3228).
- OpenClaw adapted parts of pi-mono's agent core and has since made them internal (`docs/agent-runtime-architecture.md`, `THIRD_PARTY_NOTICES.md`). Only the terminal UI still depends on a pi package.
- Both stay online the ordinary way: a service manager restarts the process (systemd `Restart=always`, launchd KeepAlive, or Docker `restart: unless-stopped`).

## Side by side

| Area | OpenClaw | Hermes Agent | Our design |
| --- | --- | --- | --- |
| Language | TypeScript, Node 24 | Python 3.11+ | Python, LangGraph |
| Stays online | One gateway process under systemd, plus a 5 minute stall watchdog | One gateway process under systemd with a watchdog ping | Bot under systemd; cron starts each run |
| Crash recovery | Boot ledger finds the crash; each interrupted session gets one "inspect state and continue" input, nothing replayed | Interrupted turn marked `unknown`, not replayed; queue blocked until `/discard` | LangGraph checkpoints, step level, tested 8 of 8 |
| Scheduler | Built in, jobs in SQLite, overdue jobs rescheduled at startup, one retry, missed runs skippable | Built in 60 s tick, jobs in JSON, advance before dispatch, grace window, backlog collapses into one run | Cron; lock per thread; recovery scan |
| Discord | Own WebSocket gateway client; buttons, approvers only, 30 minute expiry | discord.py; buttons, 300 s timeout, then deny | Buttons, approval before anything leaves the sandbox |
| Approval in scheduled runs | Supported through the same approval system | Denied outright by default (`approvals.cron_mode: deny`) | Must ask the human |
| Approval line | Exact argv, cwd, and executable, rechecked before launch | Dangerous command patterns; skipped inside sandboxes | Anything that leaves the sandbox |
| Providers | Gemini plugin; any OpenAI compatible endpoint | Native Gemini adapter; any OpenAI compatible endpoint | Professor's key, Google key as backup |
| Rate limits | Retry-After honored, up to 16 attempts per outage, then fallback | Retry-After, 3 retries, fallback chain, scheduled jobs pause until quota resets | Retry, then pause; no fallback that burns the capped key |
| Spend cap | None per key | None; iteration cap only | Daily cap we write |
| Memory | `USER.md`, `MEMORY.md`, daily notes, SQLite transcripts | `MEMORY.md`, `USER.md` (small caps), SQLite with full text search | Checkpoints, long term store, playbook |
| Self improvement | Not studied in depth | Background review pass updates memory and skills; curator never deletes | ACE style playbook, kept only if held out evals improve |
| Sandbox | Off by default; Docker with no network when on | Local by default; hardened Docker option | Locked down Docker always on |
| Security | 722 GitHub advisories Jan to Sep 2026, 14 critical, several approval bypasses | `SECURITY.md` says in process guards are heuristics | Course policy red team tests |

## Ideas to borrow

1. Restart recovery as one "inspect state and continue" input rather than replay (OpenClaw `src/gateway/session-restart-resume.ts`), paired with our checkpoints and idempotency keys.
2. An explicit missed run policy: advance the next run time before dispatch, a grace window, and collapse a backlog into one run (Hermes `website/docs/developer-guide/cron-internals.md`; OpenClaw `docs/automation/cron-jobs/how-it-works.md`).
3. Discord approval buttons with an approver check, an expiry, and deny as the default (OpenClaw `extensions/discord/src/exec-approvals.ts`; Hermes `plugins/platforms/discord/adapter_exec_approval_view.py`).
4. Bind each approval to the exact action and recheck it before running (OpenClaw `docs/tools/exec-approvals.md`).
5. Classify provider errors, honor Retry-After, and pause scheduled work until quota resets, with no fallback model on a capped key (Hermes `agent/error_classifier.py`, `cron/quota_hold.py`).
6. Wrap course files in labeled untrusted content markers (OpenClaw `src/security/external-content.ts`).
7. A background reflection pass and a curator that never deletes, as the shape for our ACE loop (Hermes `agent/background_review.py`, `agent/curator.py`).

## Where we differ, worth saying in class

- Both projects leave the sandbox off by default; ours is always on.
- Hermes blocks risky actions in scheduled runs instead of asking; ours asks.
- Neither caps spend per key; ours does, because the key is shared and capped.
- OpenClaw's advisory count shows why a small, auditable harness is a defensible choice.
