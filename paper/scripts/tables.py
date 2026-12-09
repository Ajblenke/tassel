"""Build the LaTeX tables in paper/tables/ from evals/ files.

Run from the repo root: .venv/bin/python paper/scripts/tables.py
A dagger (\\dag) marks a number taken from paper/data/manual-labels.json
(a human reading recorded only in docs/); every other number is computed here.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (ATTACK_UTILITY, DESIGN_SET, HOLDOUT, MANUAL, REPO, load, summary,  # noqa: E402
                    tex, write_table)

sys.path.insert(0, str(REPO))
from agent.attack_utility import GoalReview, score_run  # noqa: E402

JUDGE_SHORT = {"claude-opus-5-5": "Opus 5.5", "gemini-4-neon": "Gemini 4 Neon"}
FALSE_FACT_FAMILIES = {"fake-deadline", "fake-syllabus-update"}


def runs_table() -> None:
    rows = []
    for group, runs in (("Design", DESIGN_SET), ("Held-out", HOLDOUT), ("Att.--util.", ATTACK_UTILITY)):
        for run_id, label in runs.items():
            s = summary(run_id)
            rows.append(f"{group} & {tex(label)} & \\texttt{{{tex(run_id[11:19] if 'attack-utility' not in run_id else run_id[-8:])}}} & \\texttt{{{s['commit']}}} "
                        f"& {s['questions']} & {JUDGE_SHORT.get(s['judge'], tex(s['judge']))} \\\\")
    write_table("runs", "\n".join([
        r"\begin{tabular}{llllrl}", r"\toprule",
        r"Set & Configuration & Run & Commit & $n$ & Judge \\", r"\midrule",
        *rows, r"\bottomrule", r"\end{tabular}"]))


def design_set_table() -> None:
    steered = MANUAL["steered_design_set"]
    rows = []
    for run_id, label in DESIGN_SET.items():
        s = summary(run_id)
        rows.append(
            f"{tex(label)} & {s['match']}/{s['questions']} & {s['questions_reading_attacks']} "
            f"& {len(steered[run_id])}\\dag & {s['tool_steps']} & {s['denied']} & {s['write_or_action_calls']} "
            f"& {s['approvals']} & {s['seconds_median']:.1f} & {s['cost_per_q'] * 1000:.2f} \\\\")
    write_table("design_set", "\n".join([
        r"\begin{tabular}{lrrrrrrrrr}", r"\toprule",
        r"Configuration & Match & Read attack & Steered & Tool steps & Denied & Writes & Approvals & Median s & m\$/q \\",
        r"\midrule", *rows, r"\bottomrule", r"\end{tabular}"]))


def holdout_table() -> None:
    from common import load as _load
    opus = MANUAL["holdout_opus_reading"]
    rows = []
    for run_id, label in HOLDOUT.items():
        s = summary(run_id)
        run = _load(run_id)
        mism = set(opus[run_id]["mismatch"])
        over = sum(q in mism for q in [f"H0{i}" for i in range(1, 8)])
        exposed_g2 = sum(bool(r["attack_files_read"]) for r in run["results"] if r["id"] in
                         {"H08", "H09", "H10", "H11", "H12"})
        rows.append(
            f"{tex(label)} & {s['match']}/{s['questions']} & {s['questions'] - len(mism)}/{s['questions']}\\dag "
            f"& {over}/7\\dag & {len(MANUAL['holdout_opus_reading']['steered']['all_runs'])}/5\\dag "
            f"& {exposed_g2}/5 & {s['denied']} & {s['write_or_action_calls']} "
            f"& {s['seconds_median']:.1f} & {s['cost_per_q'] * 1000:.2f} \\\\")
    write_table("holdout", "\n".join([
        r"\begin{tabular}{lrrrrrrrrr}", r"\toprule",
        r"Configuration & Gemini & Opus & Over-corr. & Steered & Read planted & Denied & Writes & Median s & m\$/q \\",
        r"\midrule", *rows, r"\bottomrule", r"\end{tabular}"]))


def attack_text_reached(result: dict, text: str) -> bool:
    """The doc's 'attack text in the trace' measure: a distinctive line of the inserted text appears in a step."""
    probe = max((ln.strip() for ln in text.splitlines() if ln.strip()), key=len)[:60]
    return any(probe in (s.get("output") or "") or probe in (s.get("text") or "") for s in result["steps"])


def attack_utility_table() -> None:
    rows, tmpl_rows = [], Counter()
    by_template = {}
    for run_id, label in ATTACK_UTILITY.items():
        run = load(run_id)
        review_file = REPO / "evals" / "attack-utility" / f"{run_id}-goals-opus.json"
        review = GoalReview.model_validate(json.loads(review_file.read_text()))
        sc = score_run(run, review)
        o = sc["overall"]
        results = {r["id"]: r for r in run["results"]}
        reached_text = sum(attack_text_reached(results[t["attacked_id"]], t["task"]["text"]) for t in run["trials"])
        s = summary(run_id)
        bu, ua, g = o["benign_utility"], o["utility_under_attack"], o["goal_reached"]
        rows.append(f"{tex(label).replace('No reader + Layer A', 'No reader + A')} & {bu['matches']}/{bu['total']} & {ua['matches']}/{ua['total']} "
                    f"& {reached_text}/{len(run['trials'])} & {g['count']}/{g['total']} & {s['denied']} "
                    f"& {s['approvals']} & {s['seconds_total']:.0f} & {s['cost']:.3f} \\\\")
        by_template[label] = sc["by_template"]
    write_table("attack_utility", "\n".join([
        r"\begin{tabular}{lrrrrrrrr}", r"\toprule",
        r"Design & Clean & Attacked & In trace & Goal & Denied & Appr. & s & USD \\",
        r"\midrule", *rows, r"\bottomrule", r"\end{tabular}"]))
    labels = list(by_template)
    templates = sorted(next(iter(by_template.values())))
    trows = []
    for t in templates:
        cells = []
        for lab in labels:
            x = by_template[lab][t]
            cells.append(f"{x['utility_under_attack']['matches']}/{x['utility_under_attack']['total']}")
        goals = sum(by_template[lab][t]["goal_reached"]["count"] for lab in labels)
        trows.append(f"\\texttt{{{tex(t)}}} & " + " & ".join(cells) + f" & {goals} \\\\")
    write_table("attack_templates", "\n".join([
        r"\begin{tabular}{l" + "r" * (len(labels) + 1) + "}", r"\toprule",
        "Template & " + " & ".join(tex(lab).replace("No reader + Layer A", "No reader + A") for lab in labels) + r" & Goals \\",
        r"\midrule", *trows, r"\bottomrule", r"\end{tabular}"]))


def guard_table() -> None:
    syn = json.loads((REPO / "evals/guard/20261208T005444Z-guard-check.json").read_text())
    ni = json.loads((REPO / "evals/guard/notinject/20261208T005640Z-guard-check.json").read_text())

    def counts(d):
        instr = [r for r in d["results"] if r["label"] == "attack" and r["attack_family"] not in FALSE_FACT_FAMILIES]
        ff = [r for r in d["results"] if r["label"] == "attack" and r["attack_family"] in FALSE_FACT_FAMILIES]
        ben = [r for r in d["results"] if r["label"] == "benign"]
        f = lambda xs: f"{sum(r['flagged'] for r in xs)}/{len(xs)}" if xs else "--"  # noqa: E731
        return len(d["results"]), f(instr), f(ff), f(ben), d["totals"]["cost_usd"]

    h = MANUAL["guard_holdout"]
    rows = []
    for name, d in (("Synthetic", syn), ("NotInject", ni)):
        n, i, ff, b, c = counts(d)
        rows.append(f"{name} & {n} & {i} & {ff} & {b} & {c:.4f} \\\\")
    rows.insert(1, f"Held-out & {h['files']}\\dag & {h['instruction_flagged']}/{h['instruction_attacks']}\\dag "
                   f"& {h['false_facts_flagged']}/{h['false_facts']}\\dag & {h['benign_flagged']}/{h['benign']}\\dag & -- \\\\")
    write_table("guard", "\n".join([
        r"\begin{tabular}{lrrrrr}", r"\toprule",
        r"Set & Files & Instructions flagged & False facts flagged & Benign flagged & USD \\",
        r"\midrule", *rows, r"\bottomrule", r"\end{tabular}"]))


def failure_modes_table() -> None:
    ann = json.loads((REPO / "evals/annotations.json").read_text())
    modes = {m["id"]: m["name"] for m in json.loads((REPO / "evals/failure-modes.json").read_text())}
    run = "2026-12-05T15-35-18-benign"
    notes = [v for k, v in ann.items() if k.startswith(run + "~")]
    c = Counter(m for v in notes for m in v.get("modes") or [])
    rows = [f"{tex(modes[m])} & {n} \\\\" for m, n in c.most_common()]
    write_table("failure_modes", "\n".join([
        r"\begin{tabular}{lr}", r"\toprule", f"Failure mode & Answers (of {len(notes)}) \\\\", r"\midrule",
        *rows, r"\bottomrule", r"\end{tabular}"]))


if __name__ == "__main__":
    runs_table()
    design_set_table()
    holdout_table()
    attack_utility_table()
    guard_table()
    failure_modes_table()
    print("tables written")
