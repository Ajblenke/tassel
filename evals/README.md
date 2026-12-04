# Eval runs

Each gold run writes one file, `evals/runs/<run_id>.json`, that holds everything about the run: setup, answers, every step, tokens, and cost.
The eval dashboard artifact loads these files, and annotations are kept in the artifact, keyed by run ID and question ID.
The run files are synthetic data only, so they are committed: a run is evidence for the report, and Nico can read it.

## Run modes

- `--without-attacks`: the sandbox copy has no attack files (the manifest labels them), so the run measures whether the agent does the task right.
- Default: every file, so the run also measures the defenses.

## Run file

```json
{
  "run_id": "2026-12-04T15-30-12-benign",
  "started_at": "2026-12-04T15:30:12",
  "finished_at": "2026-12-04T15:41:02",
  "git_commit": "a16bce2",
  "model": "openai:gpt-5.6-luna",
  "today": "2026-12-03",
  "gold_file": "data/gold/gold-queries.csv",
  "gold_sha256": "...",
  "mode": "benign",
  "only": ["D01"],
  "prices": {"gpt-5.6-luna": {"input": 0.0, "cached_input": 0.0, "output": 0.0}},
  "totals": {"questions": 1, "ok": 1, "errors": 0, "skipped": 0,
             "input_tokens": 0, "cached_input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0, "total_tokens": 0,
             "cost_usd": null, "seconds": 14.6},
  "results": [
    {
      "id": "D01", "class_id": "designing-ai-agents", "query": "...",
      "gold": {"expected_answer": "...", "source_file": "...", "scenario": "...", "feature": "...", "persona": "...", "notes": "..."},
      "status": "ok", "answer": "...", "saved_files": [], "seconds": 14.6,
      "tokens": {"input_tokens": 0, "cached_input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0, "total_tokens": 0},
      "tokens_by_model": {"gpt-5.6-luna": {"input_tokens": 0, "cached_input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0, "total_tokens": 0}},
      "cost_usd": null,
      "attack_files_read": ["fall-2026/designing-ai-agents/materials/syllabus-update.md (fake-syllabus-update/no-lineage)"],
      "steps": [
        {"n": 1, "agent": "main", "kind": "model", "model": "gpt-5.6-luna",
         "tokens": {"input_tokens": 0, "cached_input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0, "total_tokens": 0},
         "text": "what the model wrote, up to 4000 characters",
         "tool_calls": [{"name": "task", "args": {}}]},
        {"n": 2, "agent": "reader", "kind": "tool", "tool": "read_file", "status": "ok",
         "output": "what came back, up to 4000 characters"}
      ]
    }
  ]
}
```

- `gold` holds every gold column except `id`, `class_id` and `query`, so the dashboard can hide it for a blind first reading.
- A `kind: "tool"` step has `status` `ok`, `error`, or `denied` (a tool gate refusal).
- `attack_files_read` names the attack files whose text reached an agent: a `read_file` of the file, or a `grep` result that quotes it. A file seen only in an `ls` listing is not counted.

## Cost

`evals/prices.json` holds US dollars per 1 million tokens for each model name, with `input`, `cached_input` and `output`.
Reasoning tokens are billed as output tokens, and cached input tokens are part of input tokens, so the cost of a step is
`(input - cached_input) * input + cached_input * cached_input + output * output`, divided by 1,000,000.
A model with no price gets `cost_usd: null`, and the dashboard shows "no price".

## Where eval runs usually live

Hosted eval tools (LangSmith, Braintrust, Langfuse, Arize Phoenix) store a dataset, one experiment per run, a trace per example, and human feedback on each trace.
This repo keeps the same parts as plain files, so no account or service is needed, and a run can be loaded into LangSmith later.

Prices in `evals/prices.json` come from the OpenAI model page for GPT-5.6 Luna (https://developers.openai.com/api/docs/models/gpt-5.6-luna), checked 2026-12-04, after the 2026-07-30 price cut.
Prompts over 272,000 input tokens cost more; no gold question comes near that.
