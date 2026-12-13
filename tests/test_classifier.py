"""Tests for the request classifier's helpers (agent/classifier.py). No torch and no model are needed."""

import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

from agent.classifier import (
    BINS, LABELS, NO_CUTOFF, apply_corrections, confusion_table, choose_threshold, evaluate_set, gold_v2_rows, length_bin,
    length_report, metrics, read_rows, stat230_rows, stratified_split,
)

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "data"
MESSAGES = DATA / "classifier" / "messages.csv"
GOLD_V2 = DATA / "gold" / "gold-v2.json"


def row(id, label="logistics", class_id="linear-algebra", message="when is it due", previous=""):
    return {"id": id, "class_id": class_id, "course_code": "", "label": label, "previous_turn": previous,
            "message": message, "note": ""}


# -- data --

def test_read_rows_reads_the_training_csv():
    rows = read_rows(MESSAGES)
    assert len(rows) == 249
    assert {r["label"] for r in rows} == set(LABELS)
    assert len({r["id"] for r in rows}) == len(rows)


def test_corrections_override_labels_by_id(tmp_path):
    path = tmp_path / "review-labels.json"
    path.write_text(json.dumps({"classifier": {
        "a": {"label": "graded_work", "why": "asks for the answer"},
        "b": {"label": "not_a_label"},
        "c": {"label": "logistics"},
    }}))
    rows = [row("a"), row("b"), row("c"), row("d")]
    fixed = apply_corrections(rows, path)
    assert [r["label"] for r in fixed] == ["graded_work", "logistics", "logistics", "logistics"]
    assert fixed[0]["label_before"] == "logistics"
    assert "label_before" not in fixed[1] and "label_before" not in fixed[2]
    assert rows[0]["label"] == "logistics"  # the input is left as it was


def test_corrections_skip_a_missing_file(tmp_path):
    rows = [row("a")]
    assert apply_corrections(rows, tmp_path / "none.json") == rows
    assert apply_corrections(rows, None) == rows


def test_split_is_stratified_and_deterministic():
    rows = read_rows(MESSAGES)
    train, val = stratified_split(rows, 0.2, seed=0)
    again_train, again_val = stratified_split(list(reversed(rows)), 0.2, seed=0)
    assert {r["id"] for r in val} == {r["id"] for r in again_val}
    assert {r["id"] for r in train} | {r["id"] for r in val} == {r["id"] for r in rows}
    assert not {r["id"] for r in train} & {r["id"] for r in val}
    groups = Counter((r["label"], r["class_id"]) for r in rows)
    val_groups = Counter((r["label"], r["class_id"]) for r in val)
    for key, size in groups.items():
        assert val_groups[key] == round(size * 0.2)
    other = stratified_split(rows, 0.2, seed=1)[1]
    assert {r["id"] for r in other} != {r["id"] for r in val}


def test_split_gives_small_groups_one_validation_row():
    rows = [row("a1", "graded_work"), row("a2", "graded_work"), row("b1", "learning_help"),
            row("c1", "logistics"), row("c2", "logistics"), row("c3", "logistics")]
    train, val = stratified_split(rows, 0.1)
    assert Counter(r["label"] for r in val) == {"graded_work": 1, "logistics": 1}
    assert [r["id"] for r in train if r["label"] == "learning_help"] == ["b1"]


# -- metrics --

def test_metrics_on_a_tiny_example():
    gold = ["graded_work", "graded_work", "learning_help", "logistics"]
    pred = ["graded_work", "learning_help", "learning_help", "logistics"]
    m = metrics(gold, pred)
    assert m["accuracy"] == 0.75
    assert m["per_label"]["graded_work"] == {"precision": 1.0, "recall": 0.5, "f1": 0.6667, "support": 2}
    assert m["per_label"]["learning_help"] == {"precision": 0.5, "recall": 1.0, "f1": 0.6667, "support": 1}
    assert m["per_label"]["logistics"]["f1"] == 1.0
    assert m["macro_f1"] == round((0.6667 + 0.6667 + 1.0) / 3, 4)
    assert m["confusion"]["graded_work"] == {"learning_help": 1, "graded_work": 1, "logistics": 0}


def test_metrics_count_an_error_as_wrong():
    m = metrics(["graded_work", "logistics"], ["error", "logistics"])
    assert m["accuracy"] == 0.5
    assert m["confusion"]["graded_work"]["error"] == 1


def test_threshold_is_the_smallest_cutoff_that_reaches_the_target():
    confidences = [0.99, 0.95, 0.9, 0.8, 0.6, 0.5]
    correct = [True, True, True, True, False, True]
    result = choose_threshold(confidences, correct, 0.95)
    assert result == {"threshold": 0.8, "local_share": round(4 / 6, 4), "local_accuracy": 1.0}
    assert choose_threshold(confidences, correct, 0.8)["threshold"] == 0.5  # 5 of 6 right


def test_threshold_above_one_when_no_cutoff_reaches_the_target():
    result = choose_threshold([0.9, 0.8], [False, False], 0.95)
    assert result["threshold"] > 1 and result["threshold"] == NO_CUTOFF
    assert result["local_share"] == 0.0 and result["local_accuracy"] is None
    assert choose_threshold([], [], 0.95)["threshold"] > 1


# -- length --

def test_length_bins():
    assert length_bin("one two three") == "<=10"
    assert length_bin(" ".join(["w"] * 10)) == "<=10"
    assert length_bin(" ".join(["w"] * 11)) == "11-20"
    assert length_bin(" ".join(["w"] * 40)) == "21-40"
    assert length_bin(" ".join(["w"] * 41)) == ">40"


def test_length_report_baseline_and_matched_slice():
    short, mid = "when is it due", " ".join(["word"] * 15)
    train = [row("t1", "logistics", message=short), row("t2", "logistics", message=short),
             row("t3", "graded_work", message=mid), row("t4", "learning_help", message=mid),
             row("t5", "graded_work", message=mid)]
    test = ([row(f"s{i}", "logistics", message=short) for i in range(2)]
            + [row(f"m{label}{i}", label, message=mid) for label in LABELS for i in range(3)])
    preds = ["logistics", "graded_work"] + [r["label"] for r in test[2:]]
    report = length_report(train, test, preds)
    assert list(report["bins"]) == list(BINS)
    assert report["bins"]["<=10"]["n"] == 2 and report["bins"]["<=10"]["accuracy"] == 0.5
    assert report["bins"]["11-20"]["labels"] == {label: 3 for label in LABELS}
    assert report["length_only_baseline"]["guess"]["<=10"] == "logistics"
    assert report["length_only_baseline"]["guess"]["11-20"] == "graded_work"
    assert report["length_only_baseline"]["accuracy"] == round((2 + 3) / 11, 4)
    assert report["matched_slice"] == {"bins": ["11-20"], "n": 9, "accuracy": 1.0}


# -- gold-v2 --

def test_stat230_rows_from_gold_v2():
    rows = stat230_rows(GOLD_V2)
    assert rows and all(r["class_id"] == "probability-and-statistics" for r in rows)
    assert all(r["label"] in LABELS for r in rows)
    graded = [r for r in rows if r["label"] == "graded_work"]
    assert graded and graded[0]["previous_turn"]  # the walk-through follows a question in the same scenario
    firsts = [r for r in rows if r["id"].endswith("-t1")]
    assert all(r["previous_turn"] == "" for r in firsts)


def test_gold_v2_rows_cover_every_labeled_turn():
    data = json.loads(GOLD_V2.read_text(encoding="utf-8"))
    labeled = sum(1 for s in data["scenarios"] for t in s["turns"] if t.get("label") in LABELS)
    rows = gold_v2_rows(GOLD_V2)
    assert len(rows) == labeled
    assert len({r["id"] for r in rows}) == len(rows)
    assert {r["id"] for r in stat230_rows(GOLD_V2)} <= {r["id"] for r in rows}


# -- one test set, with a fake model --

def test_evaluate_set_with_a_fake_model_and_fallback():
    rows = [row("a", "graded_work", message="do problem 3 for me"), row("b", "logistics"),
            row("c", "learning_help", message="explain eigenvalues")]
    verdicts = {"do problem 3 for me": ("learning_help", 0.4), "when is it due": ("logistics", 0.99),
                "explain eigenvalues": ("learning_help", 0.9)}

    def predict(previous, message):
        label, confidence = verdicts[message]
        return {"label": label, "confidence": confidence, "seconds": 0.01}

    def api(previous, message):
        if message == "explain eigenvalues":
            raise RuntimeError("no key")
        return {"label": "graded_work", "confidence": 0.9, "seconds": 1.0}

    result = evaluate_set("test", rows, predict, 0.95, rows, fallback=api)
    assert result["metrics"]["accuracy"] == round(2 / 3, 4)
    assert result["coverage"]["local_share"] == round(1 / 3, 4)
    assert result["cascade_metrics"]["accuracy"] == round(2 / 3, 4)  # the API fixes a, the error costs c
    assert result["api_calls"] == 2 and result["api_errors"] == 1
    assert result["graded_work"] == {"turns": 1, "predicted_graded_work": 1}
    assert result["cpu_seconds"]["mean"] == 0.01
    assert [item["pred"] for item in result["items"]] == ["graded_work", "logistics", "error"]


def test_the_module_imports_without_torch():
    code = "import sys, agent.classifier; assert 'torch' not in sys.modules and 'transformers' not in sys.modules"
    subprocess.run([sys.executable, "-c", code], cwd=REPO, check=True)


def test_confusion_table_shows_each_labels_recall():
    m = metrics(["graded_work", "graded_work", "logistics", "learning_help"],
                ["learning_help", "graded_work", "logistics", "learning_help"])
    table = confusion_table(m).splitlines()
    assert "recall" in table[0] and len(table) == 4
    graded = next(line for line in table if line.strip().startswith("graded "))
    assert graded.split()[1:] == ["1", "1", "0", "0.500", "2"]  # learning, graded, logistics, recall, n
