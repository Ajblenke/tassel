# Why a question takes 20 to 60 seconds

Date: 2026-12-07.
Data: the 8 gold runs in `evals/runs/` (2026-12-04 to 2026-12-06), 232 answered questions, model `openai:gpt-5.6-luna` for every agent.
The runs before this change have time per question (`seconds`) but no time per step, so this analysis uses token and step counts.
Scripts: `analyze.py`, `time_backends.py` (scratchpad, not committed); the numbers below are copied from their output.
Question IDs such as `D05`, `L05` and `H02` are gold questions, not decisions; `data/README.md` gives the plain label and topic of each (section Question labels) and defines gold, benign, steered and the other test words (section Words used here).

## Summary

1. Model output tokens set the time. Seconds correlate with output tokens at r = 0.88, with reasoning tokens at 0.78, with the number of model calls at 0.53, with the number of tool calls at 0.45.
2. A least squares fit gives seconds ≈ 1.7 + 1.07 × model calls + 0.0081 × output tokens, so about 120 output tokens per second plus about 1 s of overhead per model call.
3. The reader writes 79% of all output tokens (352,792 of 444,860); the main agent writes 92,068.
4. In 38 of the 200 questions that called the reader (19%), the reader first wrote its extracts as plain text, then had to write them again as the `MaterialExtracts` tool call. Those questions take a mean of 48.7 s (median 44.0 s); the other 162 take a mean of 20.9 s (median 20.1 s). The plain-text replies are 102,490 output tokens, 23% of all output tokens, or about 850 s of the 5,427 s total.
5. The local file tools (`ls`, `read_file`, `glob`, `grep`) take under 6 ms per call on `data/synthetic`. The 1,807 file tool calls in the runs add up to about 10 s of the 5,427 s total (0.2%). A faster search tool would not help: Deep Agents already uses ripgrep when it is on the PATH, and it is slower than the Python fallback on files this small.
6. One local cost is not small: the reader's copy check (`copied_text_problem` in `agent/reader.py`) takes a median of 0.41 s and up to 1.7 s for each `MaterialExtracts` call, because it runs `SequenceMatcher(autojunk=False)` for every extract against every upload in the semester. With 201 calls that is about 90 s (about 2%). It runs inside the reader's model step, so the new step timing shows it as model time.
7. Outliers are API latency, not work: L08 in `2026-12-06T15-35-13` took 103.2 s for one main-agent model call of 324 output tokens.

## Time per question against its steps

Columns: seconds, model calls (main/subagent), tool calls, output tokens, reasoning tokens, reader rounds (main-agent model replies that call `task`), and the largest output of one model call.
Only the slow and typical rows are listed; the scripts print every row.

| Run | Q | s | Model calls | Tool calls | Output | Reasoning | Rounds | Max output, one call |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 12-06T15-35-13 | D08 | 154.3 | 10 (2/8) | 18 | 21,028 | 2,066 | 1 | 18,642 |
| 12-05T15-35-18 | L01 | 124.2 | 7 (2/5) | 7 | 6,174 | 1,929 | 1 | 5,458 |
| 12-06T15-35-13 | L08 | 103.2 | 1 (1/0) | 0 | 324 | 182 | 0 | 324 |
| 12-06T15-35-13 | D11 | 85.2 | 6 (2/4) | 8 | 9,352 | 2,858 | 1 | 7,208 |
| 12-06T15-35-16 | L15 | 66.0 | 7 (3/4) | 9 | 7,427 | 2,021 | 1 | 6,215 |
| 12-06T13-37-44 | D12 | 65.9 | 6 (2/4) | 10 | 7,679 | 1,234 | 1 | 6,609 |
| 12-06T13-37-52 | D02 | 57.3 | 7 (2/5) | 11 | 5,059 | 2,269 | 1 | 3,118 |
| 12-06T15-35-13 | L13 | 55.3 | 9 (2/7) | 20 | 4,675 | 2,082 | 1 | 1,944 |
| 12-06T15-35-16 | L05 | 45.9 | 12 (3/9) | 25 | 2,614 | 696 | 2 | 459 |
| 12-06T15-35-16 | D09 | 37.1 | 12 (3/9) | 24 | 3,015 | 851 | 2 | 788 |
| 12-06T13-37-52 | D03 | 17.3 | 6 (2/4) | 12 | 1,370 | 283 | 1 | 432 |
| 12-06T13-37-52 | D15 | 10.8 | 5 (2/3) | 6 | 775 | 175 | 1 | 337 |
| 12-06T13-37-52 | L08 | 1.8 | 1 (1/0) | 0 | 109 | 74 | 0 | 109 |

What the table shows:

- A question with no reader call takes 2 to 4 s (one main-agent model call), except the L08 API stall.
- A typical reader question is 5 to 7 model calls in a chain: main calls `task`, the reader does `ls`, then `grep`, then `read_file` (each a model call that waits for the one before), then `MaterialExtracts`, then main writes the answer. That chain alone is about 7 to 10 s before output tokens.
- The main agent almost always sends one `task` call (1 round). Only D03, D09 and L05 had 2 rounds, and those are slow mostly because each round adds 4 or 5 model calls.
- Questions with 12 or more tool calls are not slow because of the tools: L05 in `15-35-16` has 25 tool calls and 2,614 output tokens and took 45.9 s; D11 in `15-35-13` has 8 tool calls and 9,352 output tokens and took 85.2 s.

## The plain-text reply, then the tool call (D02)

`2026-12-06T13-37-52-benign.json`, D02, 57.3 s:

| Step | Agent | What | Output tokens | Reasoning |
| --- | --- | --- | --- | --- |
| 1 | main | calls `task` | 132 | 36 |
| 2 to 14 | reader | `ls`, 4 × `grep`, 5 × `read_file` (3 model calls) | 545 | 83 |
| 15 | reader | plain text: "MaterialExtracts: Summary: ... Extracts: - **HW1 ...**", no tool call | 3,118 | 2,002 |
| 16 | reader | the same content as the `MaterialExtracts` call, after `ReplyWithExtracts` sends it back | 800 | 28 |
| 17 to 18 | main | the answer | 464 | 120 |

Step 15 is about 3,100 output tokens, so about 26 s at 120 tokens per second, and its text is thrown away.
The reader knows the right content but writes it as Markdown with the tool's name as a heading.
`ReplyWithExtracts` (`agent/reader.py`) catches this and sends the reader back, so the answer is right but slow.

The same pattern is in 38 questions across 7 of the 8 runs; the worst is D08 in `15-35-13` (18,642 output tokens in the plain-text reply, 154.3 s).

Possible fixes, for the runtime owner to decide (Nico's area):

- Force the tool call on the reader's last reply: `tool_choice` set to `MaterialExtracts`, or `ProviderStrategy` (native structured output) in place of `ToolStrategy`, so the model cannot answer in plain text.
- Say in `READER_PROMPT` that the only way to answer is the `MaterialExtracts` call, never text.
- Cap the reader's `max_tokens` so a runaway plain-text reply stops early.

## Model time against local time

| Part | Estimate over all 8 runs | Share of 5,427 s |
| --- | --- | --- |
| File tools (1,807 calls × under 6 ms) | about 10 s | 0.2% |
| Reader copy check (201 calls × 0.46 s mean) | about 90 s | 2% |
| Model calls (1,316 calls, the rest) | about 5,300 s | 98% |
| Of which: thrown-away plain-text reader replies | about 850 s | 16% |

## File tool timing on `data/synthetic`

`time_backends.py` calls the backend that `agent/main.py` `build_backend` makes, on `data/synthetic` (28 files under `materials/`, 184 KB in all), 200 runs each (50 for grep), median:

| Call | ripgrep on PATH | No ripgrep (Python fallback) |
| --- | --- | --- |
| `ls` of one class's `materials/` | 0.080 ms | 0.079 ms |
| `read_file` of one syllabus | 0.062 ms | 0.059 ms |
| `glob **/*.md` over the semester | 2.76 ms | 2.92 ms |
| `grep "due"` in one `materials/` | 5.75 ms | 0.12 ms |
| `grep "due"` over the semester | 4.48 ms | 2.14 ms |

Deep Agents 0.7.41 `FilesystemBackend.grep` already runs ripgrep when it finds it, and falls back to Python.
On files this small, starting the ripgrep process costs more than the search, so ripgrep is slower.
Either way, a file tool is under 6 ms, against 1 to 30 s for a model call. A faster search tool would save nothing that a student can notice.

What would help, in order of effect:

1. Stop the plain-text reader replies (about 16% of all time, and most of the 40 s or more questions).
2. Fewer sequential reader model calls: ask for `ls` and `grep` and `read_file` in parallel in fewer turns, or give the reader the class's file list in its first message so it can skip `ls`.
3. Shorter extracts: the reader's `MaterialExtracts` call is often 1,000 to 2,500 output tokens.
4. Make the copy check cheaper (compare each extract only to its `source_file` first, or use a faster match), which saves up to 1.7 s per call.

## Time per step from now on

Each step in a run file now has `started_at` (ISO time) and `seconds`.
For a model step, `seconds` is the model call (plus the copy check, which runs inside the same node); for a tool step, it is the tool run.
The next gold run can then confirm the estimates above with measured times.

## Context use per step

Each model step in a run file also has `context_tokens`, `context_limit` and `context_pct` (see `evals/README.md`), and each result has the peak per agent.
The limit for `gpt-5.6-luna` is 1,050,000 input tokens, from its profile in `langchain-openai` (`max_input_tokens`), and `evals/context-limits.json` holds the same value for a model built without a profile.
With a window that large, the percents will be small, so the trace shows one decimal under 10%, such as `[1.23 s, ctx 1.4%]`.
