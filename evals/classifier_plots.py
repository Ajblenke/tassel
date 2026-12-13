"""Figures for the request classifier, from the reports `python -m agent.classifier train` and `eval` write.

notebooks/classifier_results.ipynb calls these; each figure is also saved as a PNG under figures/ for the report.
The data helpers need only the standard library; matplotlib is imported when a figure is drawn
(`uv sync --group classifier`).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent
REPORTS = REPO / "evals" / "classifier"
FIGURES = REPO / "figures"
LABELS = ("learning_help", "graded_work", "logistics")
SHORT = {"learning_help": "learning", "graded_work": "graded", "logistics": "logistics", "error": "error"}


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


# -- figures --

def _save(fig: Any, name: str, folder: Path | None) -> Any:
    folder = Path(folder or FIGURES)
    folder.mkdir(parents=True, exist_ok=True)
    fig.savefig(folder / f"{name}.png", dpi=200, bbox_inches="tight")
    return fig


def plot_training(train: dict[str, Any], folder: Path | None = None) -> Any:
    import matplotlib.pyplot as plt

    s = training_series(train)
    best = train["meta"]["best_epoch"]
    fig, (left, right) = plt.subplots(1, 2, figsize=(10, 3.6))
    left.plot(s["epoch"], s["loss"], marker="o")
    left.set(title="Training loss", xlabel="epoch", ylabel="cross-entropy")
    right.plot(s["epoch"], s["accuracy"], marker="o", label="accuracy")
    right.plot(s["epoch"], s["macro_f1"], marker="s", label="macro-F1")
    right.axvline(best, color="gray", linestyle=":", label=f"kept: epoch {best}")
    right.set(title="Validation", xlabel="epoch", ylim=(0, 1))
    right.legend(loc="lower right")
    for ax in (left, right):
        ax.set_xticks(s["epoch"])
        ax.grid(alpha=0.3)
    fig.tight_layout()
    return _save(fig, "training", folder)


def plot_confusions(evaluation: dict[str, Any], folder: Path | None = None) -> Any:
    import matplotlib.pyplot as plt

    sets = evaluation["sets"]
    fig, axes = plt.subplots(1, len(sets), figsize=(4.2 * len(sets), 3.9), squeeze=False)
    for ax, result in zip(axes[0], sets):
        rows, cols, counts = confusion_grid(result["metrics"])
        top = max(1, max(max(row) for row in counts))
        ax.imshow(counts, cmap="Blues", vmin=0, vmax=top)
        for i, row in enumerate(counts):
            for j, value in enumerate(row):
                ax.text(j, i, value, ha="center", va="center", color="white" if value > top / 2 else "black")
        ax.set_xticks(range(len(cols)), [SHORT.get(c, c) for c in cols])
        ax.set_yticks(range(len(rows)), [SHORT.get(r, r) for r in rows])
        ax.set(title=f"{result['name']} (n={result['n']})", xlabel="predicted", ylabel="gold")
    fig.tight_layout()
    return _save(fig, "confusion", folder)


def plot_recall(evaluation: dict[str, Any], folder: Path | None = None) -> Any:
    import matplotlib.pyplot as plt

    table = recall_table(evaluation)
    names = list(table)
    width = 0.8 / len(LABELS)
    fig, ax = plt.subplots(figsize=(max(6, 2.4 * len(names)), 3.8))
    for k, label in enumerate(LABELS):
        xs = [i + (k - (len(LABELS) - 1) / 2) * width for i in range(len(names))]
        values = [table[name][label] for name in names]
        bars = ax.bar(xs, [v or 0 for v in values], width, label=SHORT[label])
        for bar, value in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width() / 2, (value or 0) + 0.02,
                    "n/a" if value is None else f"{value:.2f}", ha="center", fontsize=8)
    ax.set_xticks(range(len(names)), names)
    ax.set(title="Recall per label", ylabel="recall", ylim=(0, 1.12))
    ax.legend(ncols=len(LABELS), loc="upper center", bbox_to_anchor=(0.5, -0.12), frameon=False)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    return _save(fig, "recall", folder)


def plot_cutoff(train: dict[str, Any], evaluation: dict[str, Any] | None = None, folder: Path | None = None) -> Any:
    import matplotlib.pyplot as plt

    chosen = train["meta"]["threshold"]
    target = train["meta"].get("target_precision", 0.95)
    fig, (left, right) = plt.subplots(1, 2, figsize=(10, 3.8))
    for name, curve in cutoff_curves(train, evaluation).items():
        xs = [c["threshold"] for c in curve]
        left.plot(xs, [c["local_share"] for c in curve], label=name)
        right.plot(xs, [c["local_accuracy"] for c in curve], label=name)
    for ax in (left, right):
        if chosen <= 1:
            ax.axvline(chosen, color="gray", linestyle=":", label=f"chosen cutoff {chosen:.3f}")
        ax.set(xlabel="confidence cutoff", xlim=(0.3, 1.0), ylim=(0, 1.02))
        ax.grid(alpha=0.3)
    right.axhline(target, color="red", linestyle="--", linewidth=0.8, label=f"target {target:.0%}")
    left.set(title="Share of messages kept local", ylabel="share")
    right.set(title="Accuracy of the messages kept local", ylabel="accuracy")
    right.legend(fontsize=8, loc="lower right")
    if chosen > 1:
        fig.suptitle("No cutoff reached the target on validation: the cascade sends every message to the API model",
                     fontsize=9)
    fig.tight_layout()
    return _save(fig, "cascade_cutoff", folder)


def plot_length(evaluation: dict[str, Any], folder: Path | None = None) -> Any:
    import matplotlib.pyplot as plt

    table = length_table(evaluation)
    names, kinds = list(table), ["model", "length-only baseline", "model, matched slice"]
    width = 0.8 / len(kinds)
    fig, ax = plt.subplots(figsize=(max(6, 2.4 * len(names)), 3.8))
    for k, kind in enumerate(kinds):
        xs = [i + (k - 1) * width for i in range(len(names))]
        values = [table[name][kind] for name in names]
        bars = ax.bar(xs, [v or 0 for v in values], width, label=kind)
        for bar, value in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width() / 2, (value or 0) + 0.02,
                    "n/a" if value is None else f"{value:.2f}", ha="center", fontsize=8)
    ax.set_xticks(range(len(names)), names)
    ax.set(title="Accuracy against a length-only guess", ylabel="accuracy", ylim=(0, 1.12))
    ax.legend(ncols=3, loc="upper center", bbox_to_anchor=(0.5, -0.12), frameon=False)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    return _save(fig, "length_check", folder)
