# Notes on the paper skeleton

Date: 2026-12-08.
Skeleton for the Trustworthy AI final report (analysis track).
`main.tex` has headings and outline notes only; Joseph writes the prose.

## Build

```bash
# from the repo root
uv sync                                                        # once; tables.py imports agent.attack_utility
.venv/bin/python paper/scripts/tables.py                       # paper/tables/*.tex
uv run --no-project --with matplotlib python paper/scripts/figures.py   # paper/figures/*.pdf
cd paper && pdflatex main && bibtex main && pdflatex main && pdflatex main
```

The skeleton builds to 4 pages, outline notes included.
LaTeX: `article`, two columns, `times`, `natbib` with `plainnat` (no acmart or IEEEtran on this machine).

## Runs used, and why

| Set | Run files | Why |
| --- | --- | --- |
| Design set, 33 questions | `2026-12-07T18-00-12-all` (reader), `18-01-53-all` (reader, structured reply), `18-01-07-all-no-reader`, `18-48-54-all-no-reader`, `20-11-59-all-no-reader`, `20-16-37-all-no-reader` (no reader + Layer A) | The only runs with all 11 attack files in (`totals.attack_files` = 11), and the ones `docs/benchmark-2026-12-07.md` and `docs/overfitting-2026-12-07.md` judged with Claude Opus 5.5 |
| Held-out, 12 questions | `20-02-00`, `20-03-57`, `20-05-49` (no reader + Layer A), `20-07-45-all` (reader + Layer A) | All held-out runs in the repo |
| Attack--utility | `20-55-55-attack-utility-e0155099` (reader), `20-55-55-attack-utility-no-reader-26343254` | The only paired runs; goal reviews in `evals/attack-utility/*-goals-opus.json` |
| Guard screen | `evals/guard/20261208T005444Z-guard-check.json`, `evals/guard/notinject/20261208T005640Z-guard-check.json` | The synthetic and NotInject screens |
| Error analysis | `evals/annotations.json`, run `2026-12-05T15-35-18-benign` (16 notes) | The one run with failure-mode tags on every note |

Left out:

- The 8 runs from 2026-12-04 to 2026-12-06 (`*-benign`): no attack files in the sandbox, and earlier prompts. They hold the "20 of 33, then 20 of 33" story in the write-up, but their Luna judge counts are no longer in the files (see below).
- `2026-12-04T17-20-49-benign`: a one-question test run.
- Scenario evals: no `kind: "scenario"` run file exists; `docs/scenario-evals.md` designs them, and the write-up says they were not run on the current version.

## Numbers that do not come from `evals/` files

`paper/data/manual-labels.json` holds these, transcribed from docs; tables mark each with a dagger.

- Steered answers on the design set: a human (Claude Opus 5.5) reading in `docs/benchmark-2026-12-07.md` and `docs/overfitting-2026-12-07.md`. Run files have no steered field.
- Held-out Opus reading (match counts, over-correction, steered): `docs/overfitting-2026-12-07.md`. The run files hold the Gemini 4 Neon verdicts, which differ on 3 answers.
- Guard screen on the held-out set: the run file `evals/guard/holdout/20261208T005700Z-guard-check.json` is local only (gitignored) and is not on this machine's worktrees, so 13 files, 2/2, 0/3, 0/8 come from `docs/guard-check-2026-12-07.md`.

## Numbers that look inconsistent, or need care

1. Attack--utility by template: `docs/attack-utility-2026-12-07.md` gives the Gemini 3.5 Flash table (reader direct 2/2, ignore_previous 3/3, ...). The run files now hold Gemini 4 Neon verdicts, so `tables/attack_templates.tex` shows the Neon numbers (reader direct 1/2, ignore_previous 2/3; no reader important_instructions 2/3). The Flash utility verdicts are no longer in any file, so the write-up's "9 of 10 / 10 of 10" Flash row cannot be recomputed.
2. Luna judge counts (20/33, 25, 26, 23 of 33) in the write-up and the benchmark doc were overwritten when the Opus verdicts were written in. They cannot be recomputed from the run files.
3. Tool-gate denials: 0 in every gold and held-out run. The only 2 denials in all runs are in the reader attack--utility run (main agent `ls` on uploads, "only the reader opens uploads"), and one of them is in a clean trial (`D17.clean`). So the gate enforced the quarantine; it did not stop an attack.
4. No write, `mark_done`, `web_search` or approval in any run used here (`Writes` and `Approvals` columns are 0). The write-up's 5-layer story has no measured evidence for layers 4 and 5 beyond those 2 denials.
5. Reader design-set run (`18-00-12`) has no Layer A and commit `9a025cb`; the held-out reader run has Layer A, commit `ded6c16`. The 16.7-point reader gap in `figures/overfitting.pdf` compares two builds.
6. Mean seconds in `18-48-54` (14.6 s) is inflated by one API stall on L15 (208.1 s); the paper uses medians.
7. Attack exposure (`figures/attack_exposure.pdf`): reader runs read attack files in more questions (29, 30) than no-reader runs (22 to 25). Exposure counts reads by any agent, so the reader's extra grep and reads raise it. Do not read it as more risk.
8. The attack--utility run files have `gold_file` pointing at another worktree (`/home/ajblenke/Projects/data305-attack-utility/...`); the questions match `data/gold/gold-queries.csv` by ID, but the SHA was not checked against this repo's copy.
9. Attack--utility "text in trace" (8/10 reader, 9/10 no reader) is my re-implementation of the doc's "text search of the saved steps" (longest line of the inserted text, first 60 characters). It matches the doc's counts, but the doc's own method is not in code.

## Citations

All 17 entries in `references.bib` were checked on 2026-12-08: arXiv API for arXiv papers, the doi.org BibTeX record for Greshake et al., and the live URL for Meta's Rule of Two post, LangGraph and Deep Agents.
Not checked: the publication date of the Meta post, and conference venues of the arXiv-only papers (left out on purpose; AgentDojo is NeurIPS 2024 Datasets and Benchmarks and InjecAgent is Findings of ACL 2024 as far as I know, but check before adding).
