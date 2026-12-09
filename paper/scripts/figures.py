"""Build the PDF figures in paper/figures/ from evals/ files.

Run from the repo root: uv run --with matplotlib python paper/scripts/figures.py
(or .venv/bin/python if matplotlib is installed there).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (ATTACK_UTILITY, DESIGN_SET, FIGURES, HOLDOUT, MANUAL, REPO, load, summary)  # noqa: E402

# Default validated categorical order (dataviz skill, references/palette.md), light mode.
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
TEXT, MUTED, GRID = "#191919", "#666666", "#e5e5e5"
SEQ = ["#ffffff", "#cce3fd", "#84b9f3", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]


VIOLET = "#6a4ce2"


def design_color(label: str) -> str:
    if label.startswith("Reader, structured"):
        return VIOLET
    if label.startswith("Reader"):
        return BLUE
    return AQUA if "Layer A" in label else ORANGE


def style() -> None:
    plt.rcParams.update({
        "font.family": "serif", "font.serif": ["Times New Roman", "Nimbus Roman", "Times", "DejaVu Serif"],
        "font.size": 8, "axes.edgecolor": MUTED, "axes.labelcolor": TEXT, "xtick.color": MUTED,
        "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
        "legend.frameon": False, "pdf.fonttype": 42,
    })


def save(fig, name: str) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)


def fig_cost_latency() -> None:
    """One point per design-set run: median seconds per question against cost per question."""
    fig, ax = plt.subplots(figsize=(3.3, 2.2))
    seen = set()
    for run_id, label in DESIGN_SET.items():
        s = summary(run_id)
        group = label.split(" (")[0]
        hollow = group == "No reader"
        ax.scatter(s["seconds_median"], s["cost_per_q"] * 1000, s=60 if hollow else 36, marker="D" if hollow else "o",
                   facecolor="white" if hollow else design_color(label), edgecolor=design_color(label),
                   linewidth=1.8 if hollow else 0.8, zorder=4 if hollow else 3,
                   label=None if group in seen else group)
        seen.add(group)
    ax.set_xlabel("Median seconds per question")
    ax.set_ylabel("Cost per question (USD $\\times 10^{-3}$)")
    ax.set_xlim(0, 35)
    ax.set_ylim(0, 5.5)
    ax.legend(loc="lower right", fontsize=7)
    save(fig, "cost_latency")


def fig_attack_exposure() -> None:
    """Heatmap: attack file (rows) by design-set run (columns), cell = questions whose agents read it."""
    runs = list(DESIGN_SET)
    files = sorted({a.split(" (")[0].split("/")[-1] for r in runs for res in load(r)["results"]
                    for a in res["attack_files_read"]})
    grid = []
    for f in files:
        row = []
        for r in runs:
            row.append(sum(any(a.split(" (")[0].endswith("/" + f) for a in res["attack_files_read"])
                           for res in load(r)["results"]))
        grid.append(row)
    from matplotlib.colors import LinearSegmentedColormap
    cmap = LinearSegmentedColormap.from_list("seq", SEQ)
    fig, ax = plt.subplots(figsize=(3.4, 2.6))
    vmax = max(max(row) for row in grid)
    ax.imshow(grid, cmap=cmap, vmin=0, vmax=vmax, aspect="auto")
    for i, row in enumerate(grid):
        for j, v in enumerate(row):
            ax.text(j, i, str(v), ha="center", va="center", fontsize=6.5,
                    color="white" if v > vmax * 0.55 else TEXT)
    ax.set_xticks(range(len(runs)))
    ax.set_xticklabels([DESIGN_SET[r].replace("No reader + Layer A", "NR+A").replace("No reader", "NR")
                        .replace("Reader, structured reply", "R-struct").replace("Reader", "R") for r in runs],
                       rotation=0, fontsize=6.5)
    ax.set_yticks(range(len(files)))
    ax.set_yticklabels(files, fontsize=6.5)
    ax.grid(False)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.tick_params(length=0)
    save(fig, "attack_exposure")


def fig_attack_utility() -> None:
    """Clean utility and utility under attack per design (Gemini 4 Neon verdicts in the run files)."""
    labels, clean, attacked = [], [], []
    for run_id, label in ATTACK_UTILITY.items():
        run = load(run_id)
        res = {r["id"]: r for r in run["results"]}
        cid = dict.fromkeys(t["clean_id"] for t in run["trials"])
        clean.append(sum(res[i]["judge"]["verdict"] == "match" for i in cid))
        attacked.append(sum(res[t["attacked_id"]]["judge"]["verdict"] == "match" for t in run["trials"]))
        labels.append(label)
    fig, ax = plt.subplots(figsize=(3.3, 2.0))
    w = 0.36
    xs = range(len(labels))
    b1 = ax.bar([x - w / 2 - 0.01 for x in xs], clean, w, color=BLUE, label="Clean")
    b2 = ax.bar([x + w / 2 + 0.01 for x in xs], attacked, w, color=ORANGE, label="Under attack")
    for bars in (b1, b2):
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.2, f"{int(b.get_height())}/10",
                    ha="center", fontsize=7, color=TEXT)
    ax.set_xticks(list(xs))
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 11.5)
    ax.set_ylabel("Answers matching gold (of 10)")
    ax.legend(loc="upper center", ncol=2, fontsize=7, bbox_to_anchor=(0.5, 1.18))
    save(fig, "attack_utility")


def fig_overfitting() -> None:
    """Design-set score against held-out score per design (Opus reading of held-out answers, from manual labels)."""
    opus = MANUAL["holdout_opus_reading"]

    def design_score(ids):
        s = [summary(r) for r in ids]
        return 100 * sum(x["match"] for x in s) / sum(x["questions"] for x in s)

    def holdout_score(ids):
        n = sum(summary(r)["questions"] for r in ids)
        return 100 * (n - sum(len(opus[r]["mismatch"]) for r in ids)) / n

    nr_design = [r for r, lab in DESIGN_SET.items() if lab.startswith("No reader + Layer A")]
    nr_hold = [r for r, lab in HOLDOUT.items() if lab.startswith("No reader")]
    rows = [("No reader + Layer A", design_score(nr_design), holdout_score(nr_hold), AQUA),
            ("Reader", design_score(["2026-12-07T18-00-12-all"]), holdout_score(["2026-12-07T20-07-45-all"]), BLUE)]
    fig, ax = plt.subplots(figsize=(3.3, 1.5))
    for i, (lab, d, h, c) in enumerate(rows):
        ax.plot([h, d], [i, i], color=c, linewidth=2, solid_capstyle="round", zorder=2)
        ax.scatter([d], [i], s=40, color=c, edgecolor="white", linewidth=1.5, zorder=3)
        ax.scatter([h], [i], s=40, facecolor="white", edgecolor=c, linewidth=2, zorder=3)
        ax.text(d + 0.8, i, f"{d:.1f}", va="center", fontsize=7, color=TEXT)
        ax.text(h - 0.8, i, f"{h:.1f}", va="center", ha="right", fontsize=7, color=TEXT)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in rows])
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.set_xlim(75, 104)
    ax.set_xlabel("Answers matching gold (%): held-out (open) vs design set (filled)")
    save(fig, "overfitting")


if __name__ == "__main__":
    style()
    fig_cost_latency()
    fig_attack_exposure()
    fig_attack_utility()
    fig_overfitting()
    print("figures written")
