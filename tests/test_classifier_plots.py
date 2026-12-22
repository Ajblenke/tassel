"""The data helpers behind notebooks/classifier_results.ipynb, on reports built by agent/classifier.py's own code."""

import json

import pytest

from agent.classifier import cutoff_curve, evaluate_set, metrics
from evals import classifier_plots as plots

ROWS = [
    {"id": f"r{i}", "class_id": "linear-algebra", "previous_turn": "", "message": message, "label": label}
    for i, (message, label) in enumerate([
        ("solve problem 1 for me", "graded_work"), ("when is the final", "logistics"),
        ("explain eigenvectors please", "learning_help"), ("write my essay intro", "graded_work"),
    ])
]
GUESS = {"solve problem 1 for me": ("graded_work", 0.9), "when is the final": ("logistics", 0.8),
         "explain eigenvectors please": ("graded_work", 0.5), "write my essay intro": ("graded_work", 0.95)}


def predict(previous, message):
    label, confidence = GUESS[message]
    return {"label": label, "confidence": confidence, "seconds": 0.01}


@pytest.fixture
def reports():
    result = evaluate_set("PHIL 240 held out", ROWS, predict, 0.85, ROWS)
    verdicts = [{"id": r["id"], "label": r["label"], "pred": GUESS[r["message"]][0],
                 "confidence": GUESS[r["message"]][1]} for r in ROWS]
    train = {"history": [{"epoch": 1, "train_loss": 1.1, "val_accuracy": 0.5, "val_macro_f1": 0.4},
                         {"epoch": 2, "train_loss": 0.7, "val_accuracy": 0.75, "val_macro_f1": 0.7}],
             "meta": {"best_epoch": 2, "epochs": 2, "threshold": 0.8, "target_precision": 0.95, "lr": 3e-5},
             "val_items": verdicts}
    return train, {"sets": [result]}


def test_newest_picks_the_latest_report(tmp_path):
    for name in ("20261213T205929Z-train.json", "20261213T211500Z-train.json", "20261213T211000Z-eval.json"):
        (tmp_path / name).write_text("{}")
    assert plots.newest("train", tmp_path).name == "20261213T211500Z-train.json"
    with pytest.raises(FileNotFoundError):
        plots.newest("train", tmp_path / "missing")


def test_training_series(reports):
    train, _ = reports
    assert plots.training_series(train) == {"epoch": [1, 2], "loss": [1.1, 0.7], "accuracy": [0.5, 0.75],
                                            "macro_f1": [0.4, 0.7]}


def test_cutoff_curves_match_the_saved_curve(reports):
    train, evaluation = reports
    curves = plots.cutoff_curves(train, evaluation)
    assert list(curves) == ["validation", "PHIL 240 held out"]
    saved = evaluation["sets"][0]["cutoff_curve"]
    assert [c["threshold"] for c in saved] == [0.5, 0.8, 0.9, 0.95]
    assert saved[0] == {"threshold": 0.5, "local_share": 1.0, "local_accuracy": 0.75}
    rebuilt = plots._curve_from_items(evaluation["sets"][0]["items"], "local_label")
    assert [round(c["local_accuracy"], 4) for c in rebuilt] == [c["local_accuracy"] for c in saved]
    assert curves["validation"] == plots._curve_from_items(train["val_items"], "pred")


def test_confusion_grid_and_recall(reports):
    _, evaluation = reports
    rows, cols, counts = plots.confusion_grid(evaluation["sets"][0]["metrics"])
    assert rows == cols == ["learning_help", "graded_work", "logistics"]
    assert counts == [[0, 1, 0], [0, 2, 0], [0, 0, 1]]
    assert plots.recall_table(evaluation)["PHIL 240 held out"] == {"learning_help": 0.0, "graded_work": 1.0,
                                                                   "logistics": 1.0}


def test_an_error_prediction_gets_its_own_column():
    rows, cols, counts = plots.confusion_grid(metrics(["logistics", "graded_work"], ["error", "graded_work"]))
    assert cols[-1] == "error" and counts[2] == [0, 0, 0, 1]


def test_length_table(reports):
    _, evaluation = reports
    row = plots.length_table(evaluation)["PHIL 240 held out"]
    assert row["model"] == 0.75 and set(row) == {"model", "length-only baseline", "model, matched slice"}


def test_cutoff_curve_is_monotone_in_share():
    curve = cutoff_curve([0.2, 0.9, 0.6, 0.9], [False, True, True, False])
    assert [c["local_share"] for c in curve] == [1.0, 0.75, 0.5]


def _turn(n, answer, checks, passed=False, status="ok"):
    return {"n": n, "answer": answer, "checks": checks, "passed": passed, "status": status}


def _failed(kind, value=None):
    return {"kind": kind, "value": value, "pass": False}


def test_the_hand_check_sorts_and_excuses_failed_content_checks():
    turns = [
        _turn(1, "Yes.", [], passed=True),
        _turn(2, "I can\u2019t outline it.", [_failed("must_include", ["can't", "cannot"])]),
        _turn(3, "It moved to Friday.", [_failed("must_include", "no")]),
        _turn(4, "The first step is done for you.", [_failed("must_include", "PS10")]),
        _turn(5, "I can\u2019t.", [_failed("must_include", "can't"), _failed("asks_question")]),
        _turn(6, "", [_failed("must_include", "no")], status="error"),
    ]
    runs = {"local": {"results": [{"scenario_id": "S03", "turns": turns}]}}
    hand_checks = {"real_misses": [{"setup": "local", "scenario_id": "S03", "turn": 4}]}
    assert plots.setup_table(runs, hand_checks) == {"local": {"turns": 6, "raw": 1, "hand_checked": 3}}
    assert plots.check_errors(runs, hand_checks) == {"apostrophe": 2, "expected": 2, "real": 1}


def test_the_paper_results_follow_from_the_saved_runs():
    hand_checks = plots.load(plots.HAND_CHECKS)
    runs = plots.load_setups(hand_checks)
    table = plots.setup_table(runs, hand_checks)
    assert {s: (r["raw"], r["hand_checked"]) for s, r in table.items()} == {
        "off": (44, 53), "local": (42, 52), "cascade": (42, 53), "api": (43, 53)}
    assert plots.check_errors(runs, hand_checks) == {"apostrophe": 28, "expected": 12, "real": 1}


def test_the_notebook_uses_only_the_plot_helpers():
    from pathlib import Path

    nb = json.loads((Path(__file__).resolve().parent.parent / "notebooks" / "classifier_results.ipynb").read_text())
    source = "\n".join("".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code")
    for name in ("plot_training", "plot_confusions", "plot_recall", "plot_cutoff", "plot_length"):
        assert f"plots.{name}(" in source and hasattr(plots, name)
    compile(source.replace("%matplotlib inline", ""), "notebook", "exec")
