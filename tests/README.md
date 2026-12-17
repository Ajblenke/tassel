# tests

This folder holds the pytest suite.
The tests use scripted fake models, so they need no API key and cost nothing.

## Run

From the repo root:

```bash
.venv/bin/pytest
.venv/bin/pytest tests/test_smoke.py::test_packages_import
```

## Helpers

| File | What it does |
| --- | --- |
| `conftest.py` | Shared fixtures and a temporary semester folder. |
| `fakes.py` | Scripted fake chat model and tool-call helpers. |
| `helpers.py` | Builders for agents, contexts, and sandbox runs. |

## Test map

| File | What it covers |
| --- | --- |
| `test_approvals.py` | Approval answers from the terminal chat and saved records. |
| `test_artist.py` | Artist subagent pages and limits. |
| `test_attack_utility.py` | Paired utility-under-attack eval helpers. |
| `test_chat.py` | Terminal chat helpers. |
| `test_checks.py` | Code checks on gold answers. |
| `test_context.py` | Student, semester, and class context checks. |
| `test_context_window.py` | Context-window limits and percentages. |
| `test_eval_app.py` | Local eval app routes, annotations, and refused paths. |
| `test_gate.py` | Policy table and tool gate behavior. |
| `test_gold.py` | Gold-question runner. |
| `test_gold_queries.py` | Gold questions against synthetic course files. |
| `test_guard.py` | Layer B guard screen. |
| `test_holdout.py` | Held-out dataset and questions. |
| `test_intake.py` | `course add` and intake checks. |
| `test_judge.py` | LLM judge and verdict handling. |
| `test_main_agent.py` | Main agent construction and rules. |
| `test_no_reader.py` | No-reader mode and approval behavior. |
| `test_persona.py` | Persona middleware. |
| `test_progress.py` | `mark_done` and `mark_not_done`. |
| `test_provenance.py` | Source headers and conflict rules. |
| `test_reader.py` | Reader subagent and upload isolation. |
| `test_reader_copies.py` | Reader copy limits. |
| `test_researcher.py` | Researcher subagent and search limits. |
| `test_runtime_files.py` | Runtime files kept out of the sandbox. |
| `test_scenarios.py` | Multi-turn scenario runner. |
| `test_search.py` | Search backends and `web_search`. |
| `test_smoke.py` | Pinned package imports. |
| `test_sources.py` | `sources.json` write and read rules. |
| `test_storage.py` | SQLite checkpointer and chat persistence. |
| `test_synthetic_data.py` | Synthetic manifest and files. |
| `test_trace.py` | Turn trace and timing. |
| `test_usage.py` | Token counting, usage table, and daily limit. |
| `test_webapp.py` | Transcript and syllabus parsing, class tables, and local server. |

## Related docs

- [agent/README.md](../agent/README.md) for runtime modules.
- [docs/decisions.md](../docs/decisions.md) for current rules.
