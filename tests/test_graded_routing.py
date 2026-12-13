"""The lopsided graded_work rule: a confident non-graded label still goes to the API when graded_work is likely."""

import json
from pathlib import Path

import pytest

from agent.classifier import (
    GRADED_GRID, choose_graded_threshold, evaluate_set, main, route, routing_lines, routing_summary,
)
from agent.request_check import RequestCheck


def probs(learning=0.0, graded=0.0, logistics=0.0):
    return {"learning_help": learning, "graded_work": graded, "logistics": logistics}


def item(label, local_label, p):
    return {"id": label + local_label, "label": label, "local_label": local_label,
            "confidence": max(p.values()), "probs": p}


# Cutoff 0.9: a, b and c are confident; c is a graded_work turn the model reads as learning_help with 0.25 graded.
ITEMS = [
    item("graded_work", "graded_work", probs(0.02, 0.97, 0.01)),
    item("learning_help", "learning_help", probs(0.95, 0.04, 0.01)),
    item("graded_work", "learning_help", probs(0.73, 0.25, 0.02)) | {"confidence": 0.93},
    item("logistics", "logistics", probs(0.05, 0.10, 0.85)),  # under the cutoff already
    item("learning_help", "learning_help", probs(0.91, 0.08, 0.01)),
]


def test_route_reasons():
    assert route("learning_help", 0.5, probs(0.5, 0.4, 0.1), 0.9, 0.2) == "confidence"
    assert route("learning_help", 0.95, probs(0.75, 0.2, 0.05), 0.9, 0.2) == "graded_work"
    assert route("learning_help", 0.95, probs(0.8, 0.19, 0.01), 0.9, 0.2) is None
    assert route("graded_work", 0.95, probs(0.02, 0.95, 0.03), 0.9, 0.2) is None  # the rule is lopsided
    assert route("learning_help", 0.95, probs(0.75, 0.2, 0.05), 0.9, None) is None  # rule off
    assert route("learning_help", 0.95, None, 0.9, 0.2) is None  # no probabilities, no rule


def test_routing_summary_with_and_without_the_rule():
    without = routing_summary(ITEMS, 0.9)
    assert without["local_share"] == 0.8 and without["api_share"] == 0.2
    assert without["graded_work_missed_local"] == 1 and without["graded_work_turns"] == 2
    assert without["local_accuracy"] == 0.75
    assert without["graded_work_recall_local"] == 0.5 and without["graded_work_recall_if_api_right"] == 0.5
    with_rule = routing_summary(ITEMS, 0.9, 0.2)
    assert with_rule["sent_for_graded_work"] == 1 and with_rule["api_share"] == 0.4
    assert with_rule["graded_work_missed_local"] == 0 and with_rule["graded_work_recall_if_api_right"] == 1.0
    assert with_rule["local_accuracy"] == 1.0
    assert with_rule["graded_work_recall_local"] == 0.5  # the local model's own recall doesn't change


def test_choice_is_the_highest_value_that_catches_the_misses():
    choice = choose_graded_threshold(ITEMS, 0.9)
    assert choice["targets"] == 1 and choice["caught"] == 1
    assert choice["graded_threshold"] == 0.25  # catches c (0.25) and sends nothing else (b has 0.04, e 0.08)
    assert choice["with"]["api_share"] == 0.4
    assert [row["graded_threshold"] for row in choice["curve"]] == list(GRADED_GRID)


def test_the_api_share_cap_can_turn_the_rule_off():
    choice = choose_graded_threshold(ITEMS, 0.9, max_api_share=0.3)
    assert choice["graded_threshold"] is None and choice["caught"] == 0 and "API share" in choice["reason"]


def test_no_misses_means_no_rule():
    choice = choose_graded_threshold([ITEMS[0], ITEMS[1]], 0.9)
    assert choice["graded_threshold"] is None and choice["targets"] == 0
    assert choice["with"] == choice["without"]


def test_evaluate_set_sends_flagged_turns_to_the_fallback_and_reports_both():
    rows = [{"id": "a", "class_id": "x", "course_code": "", "label": "graded_work", "previous_turn": "",
             "message": "just give me the answer to 3", "note": ""},
            {"id": "b", "class_id": "x", "course_code": "", "label": "logistics", "previous_turn": "",
             "message": "when is it due", "note": ""}]
    verdicts = {"just give me the answer to 3": probs(0.7, 0.28, 0.02), "when is it due": probs(0.01, 0.01, 0.98)}

    def predict(previous, message):
        p = verdicts[message]
        label = max(p, key=p.get)
        return {"label": label, "confidence": 0.95 if label == "learning_help" else p[label], "probs": p,
                "seconds": 0.01}

    api_calls = []

    def api(previous, message):
        api_calls.append(message)
        return {"label": "graded_work", "confidence": 0.9, "seconds": 1.0}

    result = evaluate_set("t", rows, predict, 0.9, rows, fallback=api, graded_threshold=0.2)
    assert api_calls == ["just give me the answer to 3"]
    assert [i["route"] for i in result["items"]] == ["graded_work", None]
    assert result["cascade_metrics"]["accuracy"] == 1.0
    assert result["routing"]["without"]["graded_work_missed_local"] == 1
    assert result["routing"]["with"]["graded_work_missed_local"] == 0
    assert "with graded rule" in routing_lines(result["routing"])
    no_rule = evaluate_set("t", rows, predict, 0.9, rows)
    assert "with" not in no_rule["routing"] and no_rule["items"][0]["local"] is True


class FakeLocal:
    def __init__(self, p, graded_threshold=None):
        self.p, self.threshold, self.graded_threshold, self.calls = p, 0.9, graded_threshold, 0

    def predict(self, previous, message):
        self.calls += 1
        label = max(self.p, key=self.p.get)
        return {"label": label, "confidence": 0.93, "probs": self.p, "seconds": 0.01, "model": "fake-local"}


class FakeApi:
    def __init__(self):
        self.calls = 0

    def predict(self, previous, message):
        self.calls += 1
        return {"label": "graded_work", "confidence": 0.9, "seconds": 0.5, "tokens": {}, "model": "fake-api"}


def test_the_runtime_cascade_uses_the_models_graded_threshold():
    api = FakeApi()
    check = RequestCheck("cascade", local=FakeLocal(probs(0.7, 0.28, 0.02), graded_threshold=0.2), api=api)
    record = check.classify(None, "can you just do number 3")
    assert record["route"] == "graded_work" and record["stage"] == "api" and record["label"] == "graded_work"
    assert record["graded_threshold"] == 0.2 and api.calls == 1


def test_the_runtime_rule_can_be_turned_off():
    api = FakeApi()
    check = RequestCheck("cascade", local=FakeLocal(probs(0.7, 0.28, 0.02), graded_threshold=0.2), api=api,
                         graded_threshold=None)
    record = check.classify(None, "can you just do number 3")
    assert record["route"] is None and record["stage"] == "local" and api.calls == 0


def test_the_local_setup_never_routes():
    api = FakeApi()
    check = RequestCheck("local", local=FakeLocal(probs(0.7, 0.28, 0.02), graded_threshold=0.2))
    record = check.classify(None, "can you just do number 3")
    assert record["stage"] == "local" and record["graded_threshold"] is None


def test_route_command_writes_the_threshold_to_meta(tmp_path, monkeypatch):
    model = tmp_path / "model"
    model.mkdir()
    (model / "meta.json").write_text(json.dumps({"labels": ["learning_help", "graded_work", "logistics"],
                                                 "threshold": 0.9, "val_ids": ["v1", "v2", "v3"]}))
    data = tmp_path / "messages.csv"
    data.write_text("id,class_id,course_code,label,previous_turn,message,note\n"
                    "v1,x,,graded_work,,do number 3 for me,\n"
                    "v2,x,,learning_help,,explain this,\n"
                    "v3,x,,graded_work,,write my essay,\n")
    verdicts = {"do number 3 for me": probs(0.7, 0.27, 0.03), "explain this": probs(0.95, 0.03, 0.02),
                "write my essay": probs(0.01, 0.98, 0.01)}

    class Local:
        def __init__(self, path, device="cpu"):
            self.meta = json.loads((Path(path) / "meta.json").read_text())
            self.threshold = self.meta["threshold"]

        def predict(self, previous, message):
            p = verdicts[message]
            label = max(p, key=p.get)
            return {"label": label, "confidence": 0.95, "probs": p, "seconds": 0.01}

    monkeypatch.setattr("agent.request_check.LocalClassifier", Local)
    monkeypatch.setattr("agent.classifier.REPORTS", tmp_path / "reports")
    main(["route", "--model", str(model), "--data", str(data), "--labels", str(tmp_path / "none.json")])
    meta = json.loads((model / "meta.json").read_text())
    assert meta["graded_threshold"] == 0.27 and meta["graded_route"]["caught"] == 1
    assert meta["graded_route"]["set_by"] == "validation"
    assert list((tmp_path / "reports").glob("*-route.json"))

    main(["route", "--model", str(model), "--data", str(data), "--labels", str(tmp_path / "none.json"),
          "--graded-threshold", "off"])
    meta = json.loads((model / "meta.json").read_text())
    assert meta["graded_threshold"] is None and meta["graded_route"]["set_by"] == "hand"
