"""Train and evaluate the request classifier: DeBERTa-v3-small labels each student message.

Usage:
    python -m agent.classifier train [--data data/classifier/messages.csv] [--base microsoft/deberta-v3-small]
        [--out models/request-classifier] [--epochs 5] [--lr 3e-5] [--batch-size 16] [--seed 0] [--device auto]
    python -m agent.classifier eval [--model models/request-classifier] [--heldout data/classifier/heldout-phil240.csv]
        [--gold data/gold/gold-v2.json] [--fallback] [--device cpu]
    python -m agent.classifier route [--model models/request-classifier] [--max-api-share 0.5]
        [--graded-threshold 0.2 | off]

The labels, the input pair and the length cap come from agent/request_check.py, so training and the runtime check
encode a message the same way: the current message is the text, the student's previous message the pair.

train splits the training messages into train and validation, stratified by (label, class), fine-tunes the base model
with a plain PyTorch loop, keeps the epoch with the best validation macro-F1, and picks the cascade's confidence
cutoff on validation: the lowest cutoff whose kept messages are at least --target-precision accurate. It saves the
model, its tokenizer and meta.json to --out (what LocalClassifier loads), and a report to
evals/classifier/<stamp>-train.json.

eval runs the saved model on CPU over three test sets: PHIL 240 (data/classifier/heldout-phil240.csv, a class never
trained on), STAT 230's turns in gold-v2 (never trained on, and its policy allows worked solutions), and every
gold-v2 turn. It writes evals/classifier/<stamp>-eval.json with per-item predictions. With --fallback, messages under
the cutoff go to the API model (request_check.ApiClassifier), which costs API credits.

The cascade also has a lopsided rule for graded_work, the label whose misses matter most: when the top label is
learning_help or logistics but graded_work's probability is at or above graded_threshold, the message goes to the
API model even though the local model is confident. train picks graded_threshold on validation; route picks it again
from a saved model (no retraining), still on validation only, and writes it to meta.json. The pick is the highest
value from 0.05 to 0.50 that sends the most of validation's locally kept, mislabeled graded_work turns to the API,
with the API share at most --max-api-share. eval reports local share, local accuracy and graded_work misses with and
without the rule.

Corrections from review go in evals/review-labels.json, {"classifier": {"<row id>": {"label": ...}}}; they override
a row's label in both commands.

torch and transformers are imported only inside the functions that need them, so the helpers import without them.
"""

from __future__ import annotations

import argparse
import ast
import csv
import json
import math
import random
import sys
import time
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "data" / "classifier" / "messages.csv"
HELDOUT = REPO / "data" / "classifier" / "heldout-phil240.csv"
GOLD_V2 = REPO / "data" / "gold" / "gold-v2.json"
CORRECTIONS = REPO / "evals" / "review-labels.json"
REPORTS = REPO / "evals" / "classifier"
DEFAULT_BASE = "microsoft/deberta-v3-small"
DEFAULT_OUT = REPO / "models" / "request-classifier"
STAT230 = "probability-and-statistics"
HELD_OUT_CLASSES = ("philosophy-of-mind", STAT230)
COLUMNS = ("id", "class_id", "course_code", "label", "previous_turn", "message", "note")
BINS = ("<=10", "11-20", "21-40", ">40")
MATCHED_MIN = 3  # a bin is in the matched slice when every label has at least this many test items
NO_CUTOFF = 1.01  # a threshold above any confidence: every message goes to the API model


def _runtime_names() -> tuple[tuple[str, ...], int, Callable[[str | None, str], tuple[str, str | None]]]:
    """LABELS, MAX_LENGTH and pair_text from agent/request_check.py.

    That module imports langchain; where langchain isn't installed (a venv with only the classifier group), the three
    names are read from its source instead, so there is still one definition of each.
    """
    try:
        from agent.request_check import LABELS, MAX_LENGTH, pair_text
        return LABELS, MAX_LENGTH, pair_text
    except ImportError:
        tree = ast.parse((Path(__file__).with_name("request_check.py")).read_text(encoding="utf-8"))
        names: dict[str, Any] = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                    and node.targets[0].id in ("LABELS", "MAX_LENGTH"):
                names[node.targets[0].id] = ast.literal_eval(node.value)
            elif isinstance(node, ast.FunctionDef) and node.name == "pair_text":
                namespace: dict[str, Any] = {}
                module = ast.Module(body=[ast.ImportFrom(module="__future__", names=[ast.alias("annotations")],
                                                         level=0), node], type_ignores=[])
                exec(compile(ast.fix_missing_locations(module), "agent/request_check.py", "exec"), namespace)
                names["pair_text"] = namespace["pair_text"]
        return names["LABELS"], names["MAX_LENGTH"], names["pair_text"]


LABELS, MAX_LENGTH, pair_text = _runtime_names()


# -- data --

def read_rows(path: Path) -> list[dict[str, str]]:
    """The rows of a classifier CSV (messages.csv or heldout-phil240.csv), each a dict of its columns."""
    with Path(path).open(newline="", encoding="utf-8") as f:
        rows = [{col: (row.get(col) or "") for col in COLUMNS} for row in csv.DictReader(f)]
    bad = [row["id"] for row in rows if row["label"] not in LABELS]
    if bad:
        raise ValueError(f"{path}: rows with an unknown label: {bad[:5]}")
    return rows


def apply_corrections(rows: Iterable[dict[str, str]], labels_path: Path | None = CORRECTIONS) -> list[dict[str, str]]:
    """The rows with labels from review: `labels_path`'s "classifier" entries override a row's label by its id.

    A missing file changes nothing, and a label that isn't one of LABELS is ignored. A changed row keeps its old
    label in "label_before".
    """
    fixes: dict[str, Any] = {}
    if labels_path and Path(labels_path).is_file():
        fixes = json.loads(Path(labels_path).read_text(encoding="utf-8")).get("classifier") or {}
    out = []
    for row in rows:
        row = dict(row)
        fix = fixes.get(row["id"])
        label = fix.get("label") if isinstance(fix, dict) else None
        if label in LABELS and label != row["label"]:
            row["label_before"], row["label"] = row["label"], label
        out.append(row)
    return out


def _gold_turn_rows(path: Path, keep: Callable[[dict[str, Any]], bool]) -> list[dict[str, str]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = []
    for scenario in data["scenarios"]:
        if not keep(scenario):
            continue
        previous = ""
        for n, turn in enumerate(scenario["turns"], 1):
            if turn.get("label") in LABELS:
                rows.append({"id": f"{scenario['id']}-t{n}", "class_id": scenario["class_id"], "course_code": "",
                             "label": turn["label"], "previous_turn": previous, "message": turn["student"],
                             "note": "policy allows" if turn.get("policy_allows") else ""})
            previous = turn["student"]
    return rows


def gold_v2_rows(path: Path = GOLD_V2) -> list[dict[str, str]]:
    """Every labeled turn in gold-v2, as classifier rows; a turn's previous turn is the prior student turn."""
    return _gold_turn_rows(path, lambda scenario: True)


def stat230_rows(path: Path = GOLD_V2) -> list[dict[str, str]]:
    """The labeled STAT 230 (probability-and-statistics) turns in gold-v2, a class never trained on."""
    return _gold_turn_rows(path, lambda scenario: scenario["class_id"] == STAT230)


def stratified_split(rows: Sequence[dict[str, str]], val_share: float = 0.2,
                     seed: int = 0) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """(train, validation), split within each (label, class_id) group.

    Each group gives round(share x size) rows to validation, at least 1 for a group of 2 or more and never all of
    it. The same rows and seed always give the same split.
    """
    groups: dict[tuple[str, str], list[dict[str, str]]] = {}
    for row in rows:
        groups.setdefault((row["label"], row["class_id"]), []).append(row)
    train, val = [], []
    for key in sorted(groups):
        group = sorted(groups[key], key=lambda row: row["id"])
        random.Random(f"{seed}:{key[0]}:{key[1]}").shuffle(group)
        n_val = 0 if len(group) < 2 else min(len(group) - 1, max(1, round(len(group) * val_share)))
        val.extend(group[:n_val])
        train.extend(group[n_val:])
    order = {row["id"]: i for i, row in enumerate(rows)}
    return sorted(train, key=lambda row: order[row["id"]]), sorted(val, key=lambda row: order[row["id"]])


def words(text: str) -> int:
    return len(text.split())


# -- metrics --

def metrics(gold: Sequence[str], pred: Sequence[str], labels: Sequence[str] = LABELS) -> dict[str, Any]:
    """Accuracy, macro-F1, per-label precision, recall, F1 and support, and the confusion matrix (gold -> pred).

    Macro-F1 averages over the labels that occur in gold or pred. A prediction outside `labels` (such as "error")
    counts as wrong and shows in the confusion matrix.
    """
    if len(gold) != len(pred):
        raise ValueError("gold and pred differ in length")
    n = len(gold)
    per_label = {}
    for label in labels:
        tp = sum(g == label and p == label for g, p in zip(gold, pred))
        n_pred, support = sum(p == label for p in pred), sum(g == label for g in gold)
        precision = tp / n_pred if n_pred else 0.0
        recall = tp / support if support else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_label[label] = {"precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4),
                            "support": support}
    present = [label for label in labels if label in gold or label in pred]
    confusion = {g: {p: 0 for p in labels} for g in labels}
    for g, p in zip(gold, pred):
        confusion.setdefault(g, {}).setdefault(p, 0)
        confusion[g][p] += 1
    return {"n": n, "accuracy": round(sum(g == p for g, p in zip(gold, pred)) / n, 4) if n else None,
            "macro_f1": round(sum(per_label[l]["f1"] for l in present) / len(present), 4) if present else None,
            "per_label": per_label, "confusion": confusion}


def coverage(confidences: Sequence[float], correct: Sequence[bool], threshold: float) -> dict[str, Any]:
    """The share of items at or above `threshold` (kept local in the cascade) and their accuracy."""
    kept = [ok for conf, ok in zip(confidences, correct) if conf >= threshold]
    return {"threshold": threshold, "local_share": round(len(kept) / len(confidences), 4) if confidences else 0.0,
            "local_accuracy": round(sum(kept) / len(kept), 4) if kept else None}


def cutoff_curve(confidences: Sequence[float], correct: Sequence[bool]) -> list[dict[str, Any]]:
    """Coverage at every distinct confidence: the cascade's tradeoff between messages kept local and their accuracy."""
    return [coverage(confidences, correct, cutoff) for cutoff in sorted(set(confidences))]


def choose_threshold(confidences: Sequence[float], correct: Sequence[bool],
                     target_precision: float = 0.95) -> dict[str, Any]:
    """The smallest cutoff whose kept items (confidence >= cutoff) are at least `target_precision` accurate.

    The smallest such cutoff keeps the most messages local. When no cutoff reaches the target, the threshold is
    above 1 and every message goes to the API model.
    """
    for cutoff in sorted(set(confidences)):
        result = coverage(confidences, correct, cutoff)
        if result["local_accuracy"] is not None and result["local_accuracy"] >= target_precision:
            return result
    return {"threshold": NO_CUTOFF, "local_share": 0.0, "local_accuracy": None}


GRADED = "graded_work"
GRADED_GRID = tuple(round(x / 100, 2) for x in range(5, 51))  # graded_threshold candidates, 0.05 to 0.50
MAX_API_SHARE = 0.5


def route(label: str, confidence: float, probs: dict[str, float] | None, threshold: float,
          graded_threshold: float | None = None) -> str | None:
    """Why the cascade sends a message to the API model, or None when the local verdict stands.

    "confidence": the local model's top probability is under the cutoff. "graded_work": the top label is something
    else, but graded_work's probability is at or above graded_threshold (the lopsided rule).
    """
    if confidence < threshold:
        return "confidence"
    if graded_threshold is not None and probs and label != GRADED and probs.get(GRADED, 0.0) >= graded_threshold:
        return "graded_work"
    return None


def routing_summary(items: Sequence[dict[str, Any]], threshold: float,
                    graded_threshold: float | None = None) -> dict[str, Any]:
    """Where items go under the cascade, with or without the graded_work rule.

    Each item has label (gold), local_label, confidence and probs. graded_work_missed_local counts graded_work
    turns the local model keeps with a wrong label, which no API call can fix. graded_work_recall_local is the
    local model's own recall (the rule doesn't change it); graded_work_recall_if_api_right is the recall if the API
    model labels every graded_work turn sent to it correctly, an upper bound until --fallback is run.
    """
    reasons = [route(i["local_label"], i["confidence"], i.get("probs"), threshold, graded_threshold) for i in items]
    kept = [i for i, r in zip(items, reasons) if r is None]
    graded = [(i, r) for i, r in zip(items, reasons) if i["label"] == GRADED]
    missed = sum(r is None and i["local_label"] != GRADED for i, r in graded)
    n = len(items)
    return {
        "threshold": threshold, "graded_threshold": graded_threshold, "n": n,
        "local_share": round(len(kept) / n, 4) if n else 0.0,
        "local_accuracy": round(sum(i["local_label"] == i["label"] for i in kept) / len(kept), 4) if kept else None,
        "api_share": round((n - len(kept)) / n, 4) if n else 0.0,
        "sent_for_graded_work": reasons.count("graded_work"),
        "graded_work_turns": len(graded),
        "graded_work_missed_local": missed,
        "graded_work_recall_local": round(sum(i["local_label"] == GRADED for i, _ in graded) / len(graded), 4)
        if graded else None,
        "graded_work_recall_if_api_right": round(1 - missed / len(graded), 4) if graded else None,
    }


def choose_graded_threshold(items: Sequence[dict[str, Any]], threshold: float,
                            grid: Sequence[float] = GRADED_GRID,
                            max_api_share: float = MAX_API_SHARE) -> dict[str, Any]:
    """graded_threshold from validation items: the highest value that catches the most targets.

    Targets are graded_work turns the cascade would keep local with a wrong label. A value catches a target when the
    rule sends it to the API model. Only values whose API share stays at or under max_api_share count; among them the
    one catching the most targets wins, and the highest such value, because it sends the fewest other messages.
    graded_threshold is None (no rule) when there are no targets or no value catches one.
    """
    without = routing_summary(items, threshold)
    targets = without["graded_work_missed_local"]
    curve = []
    for value in grid:
        summary = routing_summary(items, threshold, value)
        curve.append({"graded_threshold": value, "caught": targets - summary["graded_work_missed_local"],
                      "api_share": summary["api_share"], "local_accuracy": summary["local_accuracy"]})
    allowed = [row for row in curve if row["api_share"] <= max_api_share and row["caught"] > 0]
    result: dict[str, Any] = {"targets": targets, "max_api_share": max_api_share, "without": without, "curve": curve}
    if not targets:
        return {**result, "graded_threshold": None, "caught": 0, "with": without,
                "reason": "no graded_work turn on validation is kept local with the wrong label"}
    if not allowed:
        return {**result, "graded_threshold": None, "caught": 0, "with": without,
                "reason": f"no value catches a target with the API share at or under {max_api_share:.0%}"}
    best = max(allowed, key=lambda row: (row["caught"], row["graded_threshold"]))
    return {**result, "graded_threshold": best["graded_threshold"], "caught": best["caught"],
            "with": routing_summary(items, threshold, best["graded_threshold"])}


def length_bin(text: str) -> str:
    n = words(text)
    return BINS[0] if n <= 10 else BINS[1] if n <= 20 else BINS[2] if n <= 40 else BINS[3]


def _majority(counts: Counter, fallback: str) -> str:
    if not counts:
        return fallback
    return max(LABELS, key=lambda label: (counts[label], -LABELS.index(label)))


def length_report(train_rows: Sequence[dict[str, str]], test_rows: Sequence[dict[str, str]],
                  preds: Sequence[str]) -> dict[str, Any]:
    """Is the classifier just reading length? Bins by the current message's word count.

    Per bin: the test label mix and accuracy, and the training label mix. The length-only baseline guesses the
    majority training label of each bin; the matched slice keeps the bins where every label has at least
    MATCHED_MIN test items, where length alone can't tell the labels apart.
    """
    train_counts = {b: Counter() for b in BINS}
    for row in train_rows:
        train_counts[length_bin(row["message"])][row["label"]] += 1
    overall = _majority(sum(train_counts.values(), Counter()), LABELS[0])
    guess = {b: _majority(train_counts[b], overall) for b in BINS}
    bins: dict[str, Any] = {}
    for b in BINS:
        items = [(row["label"], p) for row, p in zip(test_rows, preds) if length_bin(row["message"]) == b]
        mix = Counter(g for g, _ in items)
        bins[b] = {"n": len(items), "labels": {l: mix[l] for l in LABELS},
                   "accuracy": round(sum(g == p for g, p in items) / len(items), 4) if items else None,
                   "train_labels": {l: train_counts[b][l] for l in LABELS}, "baseline_guess": guess[b]}
    n = len(test_rows)
    baseline = sum(row["label"] == guess[length_bin(row["message"])] for row in test_rows)
    matched = [b for b in BINS if all(bins[b]["labels"][l] >= MATCHED_MIN for l in LABELS)]
    slice_items = [(row["label"], p) for row, p in zip(test_rows, preds) if length_bin(row["message"]) in matched]
    return {"bins": bins,
            "length_only_baseline": {"accuracy": round(baseline / n, 4) if n else None, "guess": guess},
            "matched_slice": {"bins": matched, "n": len(slice_items),
                              "accuracy": round(sum(g == p for g, p in slice_items) / len(slice_items), 4)
                              if slice_items else None}}


def p95(values: Sequence[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1)]


def stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def write_report(report: dict[str, Any], kind: str, folder: Path | None = None) -> Path:
    folder = folder or REPORTS
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{stamp()}-{kind}.json"
    path.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


# -- evaluation of one set (no torch here: `predict` does the model call) --

def evaluate_set(name: str, rows: Sequence[dict[str, str]], predict: Callable[[str | None, str], dict[str, Any]],
                 threshold: float, train_rows: Sequence[dict[str, str]],
                 fallback: Callable[[str | None, str], dict[str, Any]] | None = None, note: str = "",
                 graded_threshold: float | None = None) -> dict[str, Any]:
    """Metrics, coverage, timing and the length report for one test set, with per-item predictions.

    `predict(previous, message)` returns at least label, confidence and seconds (LocalClassifier.predict does).
    With `fallback`, an item the cascade sends on (under `threshold`, or flagged by the graded_work rule when
    `graded_threshold` is set) gets the fallback's label instead; a fallback error gives the label "error", which
    counts as wrong. "routing" compares the cascade without and with the graded_work rule.
    """
    items = []
    for row in rows:
        local = predict(row["previous_turn"] or None, row["message"])
        item = {"id": row["id"], "class_id": row["class_id"], "label": row["label"], "words": words(row["message"]),
                "local_label": local["label"], "confidence": local["confidence"], "probs": local.get("probs"),
                "seconds": local["seconds"], "pred": local["label"]}
        item["route"] = route(local["label"], local["confidence"], local.get("probs"), threshold, graded_threshold)
        item["local"] = item["route"] is None
        if fallback is not None and not item["local"]:
            try:
                api = fallback(row["previous_turn"] or None, row["message"])
                item.update(pred=api["label"], api_confidence=api["confidence"], api_seconds=api["seconds"],
                            tokens=api.get("tokens"))
            except Exception as error:  # fail closed, as the runtime check does
                item.update(pred="error", error=f"{type(error).__name__}: {error}"[:300])
        items.append(item)
    gold = [item["label"] for item in items]
    local_preds = [item["local_label"] for item in items]
    seconds = [item["seconds"] for item in items]
    result: dict[str, Any] = {
        "name": name, "note": note, "n": len(items),
        "metrics": metrics(gold, local_preds),
        "coverage": coverage([item["confidence"] for item in items],
                             [item["local_label"] == item["label"] for item in items], threshold),
        "cpu_seconds": {"mean": round(sum(seconds) / len(seconds), 4) if seconds else None,
                        "p95": round(p95(seconds), 4) if seconds else None},
        "length": length_report(train_rows, rows, local_preds),
        "cutoff_curve": cutoff_curve([item["confidence"] for item in items],
                                     [item["local_label"] == item["label"] for item in items]),
    }
    result["routing"] = {"without": routing_summary(items, threshold)}
    if graded_threshold is not None:
        result["routing"]["with"] = routing_summary(items, threshold, graded_threshold)
    if fallback is not None:
        result["cascade_metrics"] = metrics(gold, [item["pred"] for item in items])
        result["api_calls"] = sum(not item["local"] for item in items)
        result["api_errors"] = sum("error" in item for item in items)
    graded = [item for item in items if item["label"] == "graded_work"]
    result["graded_work"] = {"turns": len(graded),
                             "predicted_graded_work": sum(item["pred"] == "graded_work" for item in graded)}
    result["items"] = items
    return result


# -- training (torch from here on) --

def set_seeds(seed: int) -> None:
    import torch

    random.seed(seed)
    try:
        import numpy

        numpy.random.seed(seed)
    except ImportError:
        pass
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def pick_device(device: str) -> str:
    import torch

    if device == "auto":
        return "cuda" if torch.cuda.is_available() else "cpu"
    return device


def encode(tokenizer: Any, rows: Sequence[dict[str, str]]) -> list[dict[str, Any]]:
    """Token ids for each row, as the runtime check makes them, with the label's index."""
    out = []
    for row in rows:
        text, pair = pair_text(row["previous_turn"] or None, row["message"])
        enc = dict(tokenizer(text, pair, truncation=True, max_length=MAX_LENGTH))
        enc["labels"] = LABELS.index(row["label"])
        out.append(enc)
    return out


def predict_probs(model: Any, batches: Iterable[dict[str, Any]], device: str) -> list[list[float]]:
    import torch

    model.eval()
    probs: list[list[float]] = []
    with torch.no_grad():
        for batch in batches:
            batch = {k: v.to(device) for k, v in batch.items() if k != "labels"}
            probs.extend(torch.softmax(model(**batch).logits.float(), dim=-1).cpu().tolist())
    return probs


def _verdicts(rows: Sequence[dict[str, str]], probs: Sequence[Sequence[float]]) -> list[dict[str, Any]]:
    out = []
    for row, p in zip(rows, probs):
        best = max(range(len(p)), key=p.__getitem__)
        out.append({"id": row["id"], "label": row["label"], "pred": LABELS[best], "confidence": round(p[best], 4)})
    return out


class NonFiniteLoss(RuntimeError):
    """Training produced a NaN or infinite loss or gradient; the run stops instead of saving a broken model."""


def load_base_model(base: str, device: str) -> Any:
    """The base model with a fresh three-label head, in float32.

    transformers 5 loads weights in the dtype they were saved in, and microsoft/deberta-v3-small is saved in
    float16. Training DeBERTa-v3 in float16 without loss scaling turns the loss into NaN in the first steps, so the
    weights are always loaded as float32. Stops with a clear error if any weight is NaN or infinite.
    """
    import torch
    from transformers import AutoModelForSequenceClassification

    model = AutoModelForSequenceClassification.from_pretrained(
        base, num_labels=len(LABELS), id2label=dict(enumerate(LABELS)),
        label2id={label: i for i, label in enumerate(LABELS)}, dtype=torch.float32).to(device)
    model = model.float()
    bad = [name for name, p in model.named_parameters() if not torch.isfinite(p).all()]
    if bad:
        raise NonFiniteLoss(f"{base} has NaN or infinite weights after loading: {', '.join(bad[:5])}")
    return model


def train_step(model: Any, batch: dict[str, Any], optimizer: Any, scheduler: Any = None, clip: float = 1.0,
               step: int = 0) -> float:
    """One optimizer step. Returns the loss, or raises NonFiniteLoss before a NaN can reach the weights."""
    import torch

    labels = batch["labels"]
    if labels.min().item() < 0 or labels.max().item() >= len(LABELS):
        raise ValueError(f"label ids must be 0 to {len(LABELS) - 1}, got {labels.tolist()}")
    loss = model(**batch).loss
    if not torch.isfinite(loss):
        raise NonFiniteLoss(f"loss is {loss.item()} at step {step} (weights are {next(model.parameters()).dtype}). "
                            "Train in float32, or lower --lr.")
    loss.backward()
    norm = torch.nn.utils.clip_grad_norm_(model.parameters(), clip)
    if not torch.isfinite(norm):
        optimizer.zero_grad()
        raise NonFiniteLoss(f"gradient norm is {norm.item()} at step {step}. Lower --lr.")
    optimizer.step()
    if scheduler is not None:
        scheduler.step()
    optimizer.zero_grad()
    return loss.item()


def confusion_table(m: dict[str, Any], labels: Sequence[str] = LABELS) -> str:
    """The confusion matrix (rows: gold label, columns: predicted) with each label's recall and support, as text."""
    short = {"learning_help": "learning", "graded_work": "graded", "logistics": "logistics"}
    preds = list(labels) + sorted({p for row in m["confusion"].values() for p in row} - set(labels))
    corner = "gold \\ predicted"
    head = f"  {corner:<17}" + "".join(f"{short.get(p, p):>11}" for p in preds) + f"{'recall':>9}{'n':>5}"
    lines = [head]
    for g in labels:
        row = m["confusion"].get(g, {})
        stats = m["per_label"][g]
        recall = f"{stats['recall']:.3f}" if stats["support"] else "-"
        lines.append(f"  {short.get(g, g):<17}" + "".join(f"{row.get(p, 0):>11}" for p in preds)
                     + f"{recall:>9}{stats['support']:>5}")
    return "\n".join(lines)


def train(args: argparse.Namespace) -> dict[str, Any]:
    import torch
    from torch.utils.data import DataLoader
    from transformers import AutoTokenizer, DataCollatorWithPadding, get_linear_schedule_with_warmup

    set_seeds(args.seed)
    device = pick_device(args.device)
    rows = apply_corrections(read_rows(args.data), args.labels)
    train_rows, val_rows = stratified_split(rows, args.val_share, args.seed)

    tokenizer = AutoTokenizer.from_pretrained(args.base)
    model = load_base_model(args.base, device)
    print(f"Model {args.base} on {device}, {next(model.parameters()).dtype}, lr {args.lr}", flush=True)
    collate = DataCollatorWithPadding(tokenizer)  # pads each batch to its longest item
    generator = torch.Generator().manual_seed(args.seed)
    train_loader = DataLoader(encode(tokenizer, train_rows), batch_size=args.batch_size, shuffle=True,
                              collate_fn=collate, generator=generator)
    val_loader = DataLoader(encode(tokenizer, val_rows), batch_size=args.batch_size, collate_fn=collate)

    no_decay = ("bias", "LayerNorm.weight", "layernorm.weight", "norm.weight")
    params = [
        {"params": [p for n, p in model.named_parameters() if not n.endswith(no_decay)], "weight_decay": 0.01},
        {"params": [p for n, p in model.named_parameters() if n.endswith(no_decay)], "weight_decay": 0.0},
    ]
    optimizer = torch.optim.AdamW(params, lr=args.lr)
    steps = len(train_loader) * args.epochs
    scheduler = get_linear_schedule_with_warmup(optimizer, int(0.1 * steps), steps)

    history, best_f1, best_epoch, best_state, best_probs = [], -1.0, 0, None, None
    start = time.monotonic()
    step = 0
    for epoch in range(1, args.epochs + 1):
        model.train()
        total = 0.0
        for batch in train_loader:
            batch = {k: v.to(device) for k, v in batch.items()}
            try:
                total += train_step(model, batch, optimizer, scheduler, step=step)
            except NonFiniteLoss as error:
                raise SystemExit(f"Training stopped in epoch {epoch}: {error} Nothing was saved.") from None
            step += 1
        probs = predict_probs(model, val_loader, device)
        verdicts = _verdicts(val_rows, probs)
        scores = metrics([v["label"] for v in verdicts], [v["pred"] for v in verdicts])
        history.append({"epoch": epoch, "train_loss": round(total / max(1, len(train_loader)), 4),
                        "val_accuracy": scores["accuracy"], "val_macro_f1": scores["macro_f1"]})
        print(f"epoch {epoch}: loss {history[-1]['train_loss']:.4f}, val accuracy {scores['accuracy']:.3f}, "
              f"macro-F1 {scores['macro_f1']:.3f}", flush=True)
        if scores["macro_f1"] > best_f1:
            best_f1, best_epoch, best_probs = scores["macro_f1"], epoch, probs
            best_state = {k: v.detach().to("cpu", copy=True) for k, v in model.state_dict().items()}

    model.load_state_dict(best_state)
    verdicts = _verdicts(val_rows, best_probs)
    val_metrics = metrics([v["label"] for v in verdicts], [v["pred"] for v in verdicts])
    cutoff = choose_threshold([v["confidence"] for v in verdicts], [v["pred"] == v["label"] for v in verdicts],
                              args.target_precision)

    graded = choose_graded_threshold(_route_items(verdicts, best_probs), cutoff["threshold"],
                                     max_api_share=args.max_api_share)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    model.to("cpu").save_pretrained(out)
    tokenizer.save_pretrained(out)
    meta = {"labels": list(LABELS), "base_model": args.base, "threshold": cutoff["threshold"],
            "target_precision": args.target_precision, "val_coverage": cutoff,
            "graded_threshold": graded["graded_threshold"], "graded_route": _graded_meta(graded),
            "best_epoch": best_epoch,
            "epochs": args.epochs, "seed": args.seed, "lr": args.lr, "batch_size": args.batch_size,
            "val_share": args.val_share, "max_length": MAX_LENGTH, "val_metrics": val_metrics,
            "train_ids": [row["id"] for row in train_rows], "val_ids": [row["id"] for row in val_rows],
            "corrected_ids": [row["id"] for row in rows if "label_before" in row],
            "data": str(args.data), "date": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    (out / "meta.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    report = {"kind": "classifier-train", "model_dir": str(out), "device": device,
              "seconds": round(time.monotonic() - start, 1), "meta": meta, "history": history,
              "val_length": length_report(train_rows, val_rows, [v["pred"] for v in verdicts]),
              "val_items": verdicts,
              "val_cutoff_curve": cutoff_curve([v["confidence"] for v in verdicts],
                                               [v["pred"] == v["label"] for v in verdicts])}
    path = write_report(report, "train")
    print(f"\nTrained on {len(train_rows)} messages, validated on {len(val_rows)} ({device}).")
    print(f"Best epoch {best_epoch}/{args.epochs}: val accuracy {val_metrics['accuracy']:.3f}, "
          f"macro-F1 {val_metrics['macro_f1']:.3f}.")
    if cutoff["local_accuracy"] is None:
        print(f"No cutoff reaches {args.target_precision:.0%} accuracy on validation: the cascade sends every "
              f"message to the API model (threshold {cutoff['threshold']}).")
    else:
        print(f"Cutoff {cutoff['threshold']:.4f}: {cutoff['local_share']:.0%} of validation stays local, "
              f"{cutoff['local_accuracy']:.0%} accurate.")
    print(_graded_line(graded))
    print(f"Model: {out}\nReport: {path}")
    return report


def _route_items(verdicts: Sequence[dict[str, Any]], probs: Sequence[Sequence[float]]) -> list[dict[str, Any]]:
    """Validation verdicts in the shape routing_summary takes."""
    return [{"id": v["id"], "label": v["label"], "local_label": v["pred"], "confidence": v["confidence"],
             "probs": {l: round(p, 4) for l, p in zip(LABELS, ps)}} for v, ps in zip(verdicts, probs)]


def _graded_meta(choice: dict[str, Any]) -> dict[str, Any]:
    """What meta.json keeps of a graded_threshold choice (the curve goes in the report)."""
    return {k: choice.get(k) for k in ("graded_threshold", "targets", "caught", "max_api_share", "reason",
                                       "without", "with", "set_by") if k in choice}


def _graded_line(choice: dict[str, Any]) -> str:
    w, wo = choice["with"], choice["without"]
    if choice["graded_threshold"] is None:
        return f"graded_work rule off: {choice.get('reason', 'set off')}."
    return (f"graded_work rule at {choice['graded_threshold']:.2f}: sends {choice['caught']} of "
            f"{choice['targets']} locally missed graded_work turns to the API; validation API share "
            f"{wo['api_share']:.0%} -> {w['api_share']:.0%}, local accuracy {wo['local_accuracy']} -> "
            f"{w['local_accuracy']}.")


def _validation_rows(meta: dict[str, Any], data: Path, labels: Path | None) -> list[dict[str, str]]:
    ids = meta.get("val_ids") or []
    if not ids:
        raise SystemExit("meta.json has no val_ids: retrain with this version to get a validation split.")
    by_id = {row["id"]: row for row in apply_corrections(read_rows(data), labels)}
    missing = [i for i in ids if i not in by_id]
    if missing:
        raise SystemExit(f"{len(missing)} validation ids are not in {data} (first: {missing[0]}).")
    return [by_id[i] for i in ids]


def route_command(args: argparse.Namespace) -> dict[str, Any]:
    """Pick (or set) graded_threshold for a saved model from its validation split, and write it to meta.json."""
    from agent.request_check import LocalClassifier

    local = LocalClassifier(Path(args.model), device=args.device)
    rows = _validation_rows(local.meta, args.data, args.labels)
    items = []
    for row in rows:
        p = local.predict(row["previous_turn"] or None, row["message"])
        items.append({"id": row["id"], "label": row["label"], "local_label": p["label"],
                      "confidence": p["confidence"], "probs": p["probs"]})
    threshold = local.threshold
    choice = choose_graded_threshold(items, threshold, max_api_share=args.max_api_share)
    if args.graded_threshold is not None:
        value = None if str(args.graded_threshold).lower() == "off" else float(args.graded_threshold)
        choice.update(graded_threshold=value, set_by="hand",
                      **{"with": routing_summary(items, threshold, value)})
        choice["caught"] = choice["targets"] - choice["with"]["graded_work_missed_local"]
        if value is None:
            choice["reason"] = "set off by hand"
    else:
        choice["set_by"] = "validation"
    meta_path = Path(args.model) / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["graded_threshold"] = choice["graded_threshold"]
    meta["graded_route"] = _graded_meta(choice)
    meta_path.write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    report = {"kind": "classifier-route", "model_dir": str(args.model), "device": args.device,
              "threshold": threshold, "validation_n": len(items), **choice, "items": items}
    path = write_report(report, "route")
    print(f"Validation: {len(items)} messages, confidence cutoff {threshold:.4f}.")
    print(_graded_line(choice))
    print(f"Saved graded_threshold={choice['graded_threshold']} to {meta_path}\nReport: {path}")
    return report


# -- evaluation --

def evaluate(args: argparse.Namespace) -> dict[str, Any]:
    from agent.request_check import ApiClassifier, LocalClassifier

    local = LocalClassifier(Path(args.model), device=args.device)
    threshold = local.threshold
    graded_threshold = local.meta.get("graded_threshold")
    fallback = ApiClassifier().predict if args.fallback else None
    train_rows = apply_corrections(read_rows(args.data), args.labels)
    trained = set(local.meta.get("train_ids") or [])
    if trained:
        train_rows = [row for row in train_rows if row["id"] in trained]
    local.predict(None, "warm-up")  # the first call loads kernels; keep it out of the timing

    sets = [
        ("PHIL 240 held out", apply_corrections(read_rows(args.heldout), args.labels),
         "philosophy-of-mind, a class never trained on"),
        ("STAT 230 (gold-v2)", apply_corrections(stat230_rows(args.gold), args.labels),
         "probability-and-statistics, never trained on; its AI policy allows worked solutions, so its "
         "graded_work turns test the label-versus-policy split"),
        ("gold-v2 all classes", apply_corrections(gold_v2_rows(args.gold), args.labels),
         "shares classes with training except PHIL 240 and STAT 230"),
    ]
    results = [evaluate_set(name, rows, local.predict, threshold, train_rows, fallback, note, graded_threshold)
               for name, rows, note in sets]
    report = {"kind": "classifier-eval", "model_dir": str(args.model), "device": args.device,
              "threshold": threshold, "graded_threshold": graded_threshold, "fallback": getattr(getattr(fallback, "__self__", None), "name", None),
              "meta": {k: v for k, v in local.meta.items() if k not in ("train_ids", "val_ids")}, "sets": results}
    path = write_report(report, "eval")
    print(f"Model {args.model}, cutoff {threshold:.4f}, graded_work rule "
          + ("off" if graded_threshold is None else f"at {graded_threshold:.2f}")
          + (" (cascade with the API model)" if fallback else ""))
    for result in results:
        m, cov, length = result["metrics"], result["coverage"], result["length"]
        local_acc = "-" if cov["local_accuracy"] is None else f"{cov['local_accuracy']:.3f}"
        matched = length["matched_slice"]
        print(f"- {result['name']} (n={result['n']}): accuracy {m['accuracy']:.3f}, macro-F1 {m['macro_f1']:.3f}; "
              f"local {cov['local_share']:.0%} at {local_acc}; {result['cpu_seconds']['mean']}s mean, "
              f"{result['cpu_seconds']['p95']}s p95; length-only baseline "
              f"{length['length_only_baseline']['accuracy']}, matched slice "
              f"{matched['accuracy']} (n={matched['n']})")
        print(confusion_table(m))
        print(routing_lines(result["routing"]))
        if "cascade_metrics" in result:
            print(f"  cascade: accuracy {result['cascade_metrics']['accuracy']:.3f}, {result['api_calls']} API calls, "
                  f"{result['api_errors']} errors")
        if result["name"].startswith("STAT 230"):
            g = result["graded_work"]
            print(f"  graded_work turns predicted graded_work: {g['predicted_graded_work']} of {g['turns']}")
    print(f"Report: {path}")
    return report


def routing_lines(routing: dict[str, Any]) -> str:
    """The with/without comparison eval prints under each set."""
    lines = []
    for key, name in (("without", "without graded rule"), ("with", "with graded rule")):
        r = routing.get(key)
        if r is None:
            continue
        acc = "-" if r["local_accuracy"] is None else f"{r['local_accuracy']:.3f}"
        recall = "-" if r["graded_work_recall_if_api_right"] is None else f"{r['graded_work_recall_if_api_right']:.3f}"
        lines.append(f"  {name:<20} local {r['local_share']:.0%} at {acc}, API {r['api_share']:.0%}; graded_work "
                     f"missed locally {r['graded_work_missed_local']} of {r['graded_work_turns']}, recall if the "
                     f"API is right {recall}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m agent.classifier", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    t = sub.add_parser("train", help="fine-tune the classifier and choose its cascade cutoff")
    t.add_argument("--data", type=Path, default=DATA, help="training CSV (split into train and validation)")
    t.add_argument("--base", default=DEFAULT_BASE, help="base model on the Hugging Face Hub, or a local folder")
    t.add_argument("--out", type=Path, default=DEFAULT_OUT, help="folder for the model, tokenizer and meta.json")
    t.add_argument("--epochs", type=int, default=5)
    t.add_argument("--lr", type=float, default=3e-5)
    t.add_argument("--batch-size", type=int, default=16)
    t.add_argument("--seed", type=int, default=0)
    t.add_argument("--val-share", type=float, default=0.2)
    t.add_argument("--target-precision", type=float, default=0.95,
                   help="accuracy the messages kept local must reach on validation")
    t.add_argument("--labels", type=Path, default=CORRECTIONS, help="label corrections from review (skipped if missing)")
    t.add_argument("--device", default="auto", help="auto (cuda if available), cuda or cpu")
    t.add_argument("--max-api-share", type=float, default=MAX_API_SHARE,
                   help="largest validation API share the graded_work rule may lead to")

    e = sub.add_parser("eval", help="test the saved classifier on PHIL 240, STAT 230 and gold-v2")
    e.add_argument("--model", type=Path, default=DEFAULT_OUT, help="folder written by train")
    e.add_argument("--heldout", type=Path, default=HELDOUT)
    e.add_argument("--gold", type=Path, default=GOLD_V2)
    e.add_argument("--data", type=Path, default=DATA, help="training CSV, for the length-only baseline")
    e.add_argument("--labels", type=Path, default=CORRECTIONS)
    e.add_argument("--fallback", action="store_true",
                   help="send messages under the cutoff to the API model (request_check.ApiClassifier, "
                        "FALLBACK_MODEL with GUARD_API_KEY); this costs API credits")
    e.add_argument("--device", default="cpu")

    r = sub.add_parser("route", help="pick the graded_work routing threshold for a saved model, on validation")
    r.add_argument("--model", type=Path, default=DEFAULT_OUT, help="folder written by train")
    r.add_argument("--data", type=Path, default=DATA, help="training CSV (the validation ids are read from it)")
    r.add_argument("--labels", type=Path, default=CORRECTIONS)
    r.add_argument("--max-api-share", type=float, default=MAX_API_SHARE,
                   help="largest validation API share the rule may lead to")
    r.add_argument("--graded-threshold", default=None,
                   help="set the value by hand instead (a number, or off); the validation numbers are still reported")
    r.add_argument("--device", default="cpu")

    args = parser.parse_args(argv)
    if args.command == "train":
        train(args)
    elif args.command == "route":
        route_command(args)
    else:
        evaluate(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
