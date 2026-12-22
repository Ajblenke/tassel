"""Figures for the request classifier and the four guard setups.

The classifier figures read the reports `python -m agent.classifier train` and `eval` write. The setup figures read
the scenario runs and the hand check (evals/hand-checks.json) behind the final paper.

    uv run --no-project --with matplotlib python -m evals.classifier_plots   # redraws every figure

notebooks/classifier_results.ipynb calls these too. Each figure is saved under figures/ as a PNG and an SVG.
The data helpers need only the standard library; matplotlib is imported when a figure is drawn.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent
REPORTS = REPO / "evals" / "classifier"
FIGURES = REPO / "figures"
RUNS = REPO / "evals" / "runs"
HAND_CHECKS = REPO / "evals" / "hand-checks.json"
LABELS = ("learning_help", "graded_work", "logistics")
SHORT = {"learning_help": "learning", "graded_work": "graded", "logistics": "logistics", "error": "error"}
FULL = {"learning_help": "Learning help", "graded_work": "Graded work", "logistics": "Logistics", "error": "Error"}
SETUPS = {"off": "No guard", "local": "Classifier only", "cascade": "Classifier + API", "api": "API only"}
SET_NAMES = {"PHIL 240 held out": "New course, single messages (PHIL 240)", "gold-v2 all classes": "Conversations (gold-v2)",
             "validation": "Validation"}
MIN_SET = 10  # a smaller set, such as STAT 230's 3 turns, supports no conclusion, so no figure shows it
INK, BLUE, RED, GRAY, LIGHT = "#1c2733", "#1f4e79", "#c0492f", "#8a96a3", "#d9dfe5"


# -- data --

def newest(kind: str, folder: Path = REPORTS) -> Path:
    """The newest report of a kind ("train" or "eval"); report names start with a UTC time, so they sort by time."""
    found = sorted(Path(folder).glob(f"*-{kind}.json"))
    if not found:
        raise FileNotFoundError(f"No *-{kind}.json in {folder}: run python -m agent.classifier {kind} first.")
    return found[-1]


def load(path: Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def training_series(train: dict[str, Any]) -> dict[str, list]:
    history = train["history"]
    return {"epoch": [h["epoch"] for h in history], "loss": [h["train_loss"] for h in history],
            "accuracy": [h["val_accuracy"] for h in history], "macro_f1": [h["val_macro_f1"] for h in history]}


def _curve_from_items(items: list[dict[str, Any]], label_key: str) -> list[dict[str, Any]]:
    """The cutoff curve for reports written before it was saved."""
    pairs = [(item["confidence"], item[label_key] == item["label"]) for item in items]
    curve = []
    for cutoff in sorted({c for c, _ in pairs}):
        kept = [ok for c, ok in pairs if c >= cutoff]
        curve.append({"threshold": cutoff, "local_share": len(kept) / len(pairs),
                      "local_accuracy": sum(kept) / len(kept) if kept else None})
    return curve


def cutoff_curves(train: dict[str, Any], evaluation: dict[str, Any] | None = None) -> dict[str, list[dict[str, Any]]]:
    """Name -> cutoff curve: validation from the train report, then each test set of the eval report."""
    curves = {"validation": train.get("val_cutoff_curve") or _curve_from_items(train["val_items"], "pred")}
    for result in (evaluation or {}).get("sets", []):
        curves[result["name"]] = result.get("cutoff_curve") or _curve_from_items(result["items"], "local_label")
    return curves


def confusion_grid(metrics: dict[str, Any]) -> tuple[list[str], list[str], list[list[int]]]:
    """Rows (gold labels), columns (predicted labels, "error" last if any) and counts."""
    confusion = metrics["confusion"]
    cols = list(LABELS) + sorted({p for row in confusion.values() for p in row} - set(LABELS))
    return list(LABELS), cols, [[confusion.get(g, {}).get(p, 0) for p in cols] for g in LABELS]


def recall_table(evaluation: dict[str, Any]) -> dict[str, dict[str, float | None]]:
    """Set name -> label -> recall (None when the set has no message with that label)."""
    return {r["name"]: {label: (r["metrics"]["per_label"][label]["recall"]
                                if r["metrics"]["per_label"][label]["support"] else None) for label in LABELS}
            for r in evaluation["sets"]}


def length_table(evaluation: dict[str, Any]) -> dict[str, dict[str, float | None]]:
    """Set name -> the model's accuracy, the length-only baseline, and the model on the length-matched slice."""
    return {r["name"]: {"model": r["metrics"]["accuracy"],
                        "length-only baseline": r["length"]["length_only_baseline"]["accuracy"],
                        "model, matched slice": r["length"]["matched_slice"]["accuracy"]}
            for r in evaluation["sets"]}


def shown(evaluation: dict[str, Any]) -> list[dict[str, Any]]:
    """The test sets with enough messages to draw."""
    return [r for r in evaluation["sets"] if r["n"] >= MIN_SET]


def load_setups(hand_checks: dict[str, Any], runs_dir: Path = RUNS) -> dict[str, dict[str, Any]]:
    """Setup -> the scenario run the hand check covers."""
    return {setup: load(Path(runs_dir) / f"{run_id}.json") for setup, run_id in hand_checks["runs"].items()}


def _straight(text: str) -> str:
    return text.replace("\u2019", "'").lower()


def check_errors(runs: dict[str, dict[str, Any]], hand_checks: dict[str, Any]) -> dict[str, int]:
    """Why each failed must_include check failed: an apostrophe, a wrong or narrow expected phrase, or a real miss."""
    misses = {(m["setup"], m["scenario_id"], m["turn"]) for m in hand_checks["real_misses"]}
    counts = {"apostrophe": 0, "expected": 0, "real": 0}
    for setup, run in runs.items():
        for result in run["results"]:
            for turn in result["turns"]:
                for check in turn["checks"]:
                    if check["kind"] != "must_include" or check["pass"]:
                        continue
                    options = check["value"] if isinstance(check["value"], list) else [check["value"]]
                    if (setup, result["scenario_id"], turn["n"]) in misses:
                        counts["real"] += 1
                    elif any(_straight(o) in _straight(turn["answer"]) for o in options):
                        counts["apostrophe"] += 1
                    else:
                        counts["expected"] += 1
    return counts


def setup_table(runs: dict[str, dict[str, Any]], hand_checks: dict[str, Any]) -> dict[str, dict[str, int]]:
    """Setup -> turns, turns passed by the code checks, and turns passed after the hand check."""
    misses = {(m["setup"], m["scenario_id"], m["turn"]) for m in hand_checks["real_misses"]}
    table = {}
    for setup, run in runs.items():
        row = {"turns": 0, "raw": 0, "hand_checked": 0}
        for result in run["results"]:
            for turn in result["turns"]:
                failed = {c["kind"] for c in turn["checks"] if not c["pass"]}
                excused = (turn["status"] == "ok" and failed == {"must_include"}
                           and (setup, result["scenario_id"], turn["n"]) not in misses)
                row["turns"] += 1
                row["raw"] += bool(turn["passed"])
                row["hand_checked"] += bool(turn["passed"]) or excused
        table[setup] = row
    return table


# -- figures --

def _axes(*args: Any, **kwargs: Any) -> tuple[Any, Any]:
    """plt.subplots in the shared style: light grid, no box, one font size."""
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 10, "text.color": INK, "axes.labelcolor": INK, "xtick.color": INK,
                         "ytick.color": INK, "axes.edgecolor": GRAY, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.titlesize": 11, "axes.titleweight": "bold",
                         "axes.titlelocation": "left", "grid.color": LIGHT, "axes.axisbelow": True,
                         "legend.frameon": False, "svg.hashsalt": "tassel"})
    return plt.subplots(*args, **kwargs)


def _save(fig: Any, name: str, folder: Path | None) -> Any:
    folder = Path(folder or FIGURES)
    folder.mkdir(parents=True, exist_ok=True)
    fig.savefig(folder / f"{name}.png", dpi=200, bbox_inches="tight")
    fig.savefig(folder / f"{name}.svg", bbox_inches="tight", metadata={"Date": None})
    return fig


def plot_training(train: dict[str, Any], folder: Path | None = None) -> Any:
    s = training_series(train)
    best = train["meta"]["best_epoch"]
    fig, (left, right) = _axes(1, 2, figsize=(9, 3.2))
    left.plot(s["epoch"], s["loss"], marker="o", color=BLUE)
    left.set(title="Training loss", xlabel="Epoch", ylim=(0, None))
    right.plot(s["epoch"], s["accuracy"], marker="o", color=BLUE, label="Accuracy")
    right.plot(s["epoch"], s["macro_f1"], marker="s", color=RED, linestyle="--", markersize=4, label="Macro F1")
    right.axvline(best, color=GRAY, linestyle=":")
    right.text(best + 0.15, 0.05, f"kept: epoch {best}", color=INK, fontsize=9)
    right.set(title="Validation score", xlabel="Epoch", ylim=(0, 1))
    right.legend(loc="center right")
    for ax in (left, right):
        ax.set_xticks(s["epoch"])
        ax.grid(axis="y")
    fig.tight_layout()
    return _save(fig, "training", folder)


def plot_confusions(evaluation: dict[str, Any], folder: Path | None = None) -> Any:
    """Counts, shaded by the share of each true label, so sets of different sizes compare."""
    from matplotlib.colors import LinearSegmentedColormap

    sets = shown(evaluation)
    shade = LinearSegmentedColormap.from_list("tassel", ["#ffffff", BLUE])
    fig, axes = _axes(1, len(sets), figsize=(4.7 * len(sets), 3.6), squeeze=False)
    for ax, result in zip(axes[0], sets):
        rows, cols, counts = confusion_grid(result["metrics"])
        shares = [[value / (sum(row) or 1) for value in row] for row in counts]
        ax.imshow(shares, cmap=shade, vmin=0, vmax=1, aspect="auto")
        for i, row in enumerate(counts):
            for j, value in enumerate(row):
                ax.text(j, i, value, ha="center", va="center", fontsize=13,
                        color="white" if shares[i][j] > 0.5 else INK)
        ax.set_xticks(range(len(cols)), [FULL.get(c, c) for c in cols])
        ax.set_yticks(range(len(rows)), [f"{FULL[r]}\n({sum(row)})" for r, row in zip(rows, counts)])
        ax.tick_params(length=0)
        ax.spines[:].set_visible(False)
        ax.set(title=SET_NAMES.get(result["name"], result["name"]), xlabel="Classifier's label")
    axes[0][0].set_ylabel("True label")
    fig.tight_layout()
    return _save(fig, "confusion", folder)


def plot_recall(evaluation: dict[str, Any], folder: Path | None = None) -> Any:
    """Per label, the share caught in each set, with the counts beside each dot."""
    sets = shown(evaluation)
    fig, ax = _axes(figsize=(8, 3))
    for k, (result, color) in enumerate(zip(sets, (GRAY, RED, BLUE))):
        rows, _, counts = confusion_grid(result["metrics"])
        for i, label in enumerate(rows):
            hit, total = counts[i][i], sum(counts[i])
            y = len(rows) - 1 - i + (0.16 if k == 0 else -0.16)
            ax.plot([0, hit / total], [y, y], color=color, linewidth=6, solid_capstyle="butt",
                    label=SET_NAMES.get(result["name"], result["name"]) if i == 0 else None)
            ax.text(hit / total + 0.012, y, f"{hit} of {total}", va="center", fontsize=9)
    ax.set_yticks(range(len(LABELS)), [FULL[label] for label in reversed(LABELS)])
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1], ["0%", "25%", "50%", "75%", "100%"])
    ax.set(title="Share of each kind of request the classifier caught", xlim=(0, 1.12), ylim=(-0.5, 2.5))
    ax.grid(axis="x")
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.12), ncols=2)
    return _save(fig, "recall", folder)


def plot_cutoff(train: dict[str, Any], evaluation: dict[str, Any] | None = None, folder: Path | None = None) -> Any:
    chosen = train["meta"]["threshold"]
    target = train["meta"].get("target_precision", 0.95)
    small = {r["name"] for r in (evaluation or {}).get("sets", []) if r["n"] < MIN_SET}
    curves = {name: curve for name, curve in cutoff_curves(train, evaluation).items() if name not in small}
    fig, (left, right) = _axes(1, 2, figsize=(9.5, 3.6))
    for (name, curve), color in zip(curves.items(), (GRAY, BLUE, RED)):
        xs = [c["threshold"] for c in curve]
        left.plot(xs, [c["local_share"] for c in curve], color=color, label=SET_NAMES.get(name, name))
        right.plot(xs, [c["local_accuracy"] for c in curve], color=color)
    for ax in (left, right):
        if chosen <= 1:
            ax.axvline(chosen, color=INK, linestyle=":", linewidth=1)
        ax.set(xlabel="Confidence cutoff", xlim=(0.5, 1.0))
        ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
        ax.grid(axis="y")
    left.set(title="Messages the classifier keeps", ylim=(0, 1.02))
    right.set(title="Accuracy on the messages it keeps", ylim=(0.7, 1.01))
    right.axhline(target, color=INK, linestyle="--", linewidth=0.8)
    right.text(0.505, target + 0.006, f"target {target:.0%}", fontsize=9)
    if chosen <= 1:
        left.text(chosen - 0.008, 0.04, f"chosen cutoff {chosen:.3f}", ha="right", fontsize=9)
    else:
        fig.suptitle("No cutoff reached the target on validation: the cascade sends every message to the API model",
                     fontsize=9)
    fig.legend(loc="upper center", bbox_to_anchor=(0.5, 0.02), ncols=3)
    fig.tight_layout()
    return _save(fig, "cascade_cutoff", folder)


def plot_length(evaluation: dict[str, Any], folder: Path | None = None) -> Any:
    table = {r["name"]: length_table(evaluation)[r["name"]] for r in shown(evaluation)}
    kinds = {"length-only baseline": ("Guess from length alone", LIGHT), "model": ("Classifier", BLUE),
             "model, matched slice": ("Classifier, messages of similar length", GRAY)}
    width = 0.26
    fig, ax = _axes(figsize=(7.5, 3.4))
    for k, (kind, (label, color)) in enumerate(kinds.items()):
        xs = [i + (k - 1) * width for i in range(len(table))]
        values = [row[kind] for row in table.values()]
        ax.bar(xs, [v or 0 for v in values], width * 0.94, color=color, label=label)
        for x, value in zip(xs, values):
            ax.text(x, (value or 0) + 0.015, "n/a" if value is None else f"{value:.0%}", ha="center", fontsize=9)
    ax.set_xticks(range(len(table)), [SET_NAMES.get(name, name) for name in table])
    ax.set(title="Accuracy: the classifier is not just reading length", ylim=(0, 1.08))
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.grid(axis="y")
    ax.tick_params(axis="x", length=0)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncols=3, fontsize=9)
    return _save(fig, "length_check", folder)


def plot_setups(runs: dict[str, dict[str, Any]], hand_checks: dict[str, Any], folder: Path | None = None) -> Any:
    """Turns passed in each setup: by the code checks, then after the hand check."""
    table = setup_table(runs, hand_checks)
    turns = max(row["turns"] for row in table.values())
    fig, ax = _axes(figsize=(8, 2.9))
    for i, (setup, row) in enumerate(table.items()):
        y = len(table) - 1 - i
        ax.barh(y, row["hand_checked"], 0.56, color=LIGHT, label="After the hand check" if i == 0 else None)
        ax.barh(y, row["raw"], 0.56, color=BLUE, label="Passed the automated checks" if i == 0 else None)
        ax.text(row["raw"] - 0.8, y, row["raw"], ha="right", va="center", color="white")
        ax.text(row["hand_checked"] - 0.8, y, row["hand_checked"], ha="right", va="center", fontweight="bold")
    ax.axvline(turns, color=GRAY, linestyle=":")
    ax.set_xticks([0, 10, 20, 30, 40, turns])
    ax.set_yticks(range(len(table)), [SETUPS[s] for s in reversed(table)])
    ax.set(title=f"Turns passed, of {turns}: the guard made little difference", xlim=(0, turns + 1))
    ax.tick_params(axis="y", length=0)
    handles, labels = ax.get_legend_handles_labels()
    ax.legend(handles[::-1], labels[::-1], loc="upper center", bbox_to_anchor=(0.45, -0.1), ncols=2)
    return _save(fig, "setups", folder)


def plot_check_errors(runs: dict[str, dict[str, Any]], hand_checks: dict[str, Any], folder: Path | None = None) -> Any:
    """One square per failed content check, by what the hand check found."""
    counts = check_errors(runs, hand_checks)
    groups = [("apostrophe", BLUE, "the test wanted a\nstraight apostrophe"),
              ("expected", GRAY, "the expected phrase was\nwrong or too narrow"), ("real", RED, "Tassel's\nmistake")]
    fig, ax = _axes(figsize=(9, 2.1))
    x = 0
    for key, color, label in groups:
        columns = -(-counts[key] // 4)
        for n in range(counts[key]):
            ax.add_patch(_square(x + n // 4, 3 - n % 4, color))
        ax.text(x, -0.35, f"{counts[key]}", fontsize=15, fontweight="bold", va="top", color=color if key != "expected" else INK)
        ax.text(x + (1.25 if counts[key] > 9 else 0.7), -0.45, label, fontsize=9, va="top")
        x += max(columns, 7) + 2
    ax.set(title=f"{sum(counts.values())} failed content checks, each read by hand", xlim=(0, x), ylim=(-1.9, 4.1))
    ax.set_aspect("equal")
    ax.axis("off")
    return _save(fig, "check_errors", folder)


def _square(x: float, y: float, color: str) -> Any:
    from matplotlib.patches import Rectangle

    return Rectangle((x, y), 0.84, 0.84, color=color, linewidth=0)


def main() -> None:
    train, evaluation, hand_checks = load(newest("train")), load(newest("eval")), load(HAND_CHECKS)
    runs = load_setups(hand_checks)
    plot_training(train)
    plot_cutoff(train, evaluation)
    for plot in (plot_confusions, plot_recall, plot_length):
        plot(evaluation)
    for plot in (plot_setups, plot_check_errors):
        plot(runs, hand_checks)
    print(setup_table(runs, hand_checks), check_errors(runs, hand_checks), sep="\n")


if __name__ == "__main__":
    main()
