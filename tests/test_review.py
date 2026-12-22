"""The "Label new data" page's data: loaders, label checks, the grader split, agreement, and the app's endpoints."""

import csv
import json
import threading
from pathlib import Path

import pytest

from evals import review
from evals.app import EvalServer
from tests.test_eval_app import request

COLUMNS = ["id", "class_id", "course_code", "label", "previous_turn", "message", "note"]


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def page(path: str, html: str | None = "<p>Eigenvalues</p>") -> dict:
    out = {"path": path, "text": "Eigenvalues", "sources": ["lecture-notes.md"],
           "cited_files": {"lecture-notes.md": "materials/lecture-notes.md"},
           "checks": [{"kind": "page_safe", "value": "ok", "pass": True},
                      {"kind": "has_sources", "value": ["lecture-notes.md"], "pass": False}],
           "grader": {"page": path, "page_text": "Eigenvalues",
                      "cited_files": {"materials/lecture-notes.md": "Av = λv"}, "ai_policy": "No PS answers."}}
    if html is not None:
        out["html"] = html
    return out


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    write_csv(tmp_path / "data/classifier/messages.csv", [
        {"id": "g001", "class_id": "linear-algebra", "course_code": "MATH 221", "label": "graded_work",
         "previous_turn": "", "message": "just give me the answer", "note": ""},
        {"id": "l001", "class_id": "designing-ai-agents", "course_code": "DATA 305", "label": "logistics",
         "previous_turn": "hi", "message": "when is it due?", "note": "edge"},
        {"id": "../bad", "class_id": "x", "course_code": "X", "label": "logistics",
         "previous_turn": "", "message": "skipped: not a safe id", "note": ""},
    ])
    write_csv(tmp_path / "data/classifier/heldout-phil240.csv", [
        {"id": "g021", "class_id": "philosophy-of-mind", "course_code": "PHIL 240", "label": "graded_work",
         "previous_turn": "", "message": "write my reading response", "note": ""},
    ])
    gold = tmp_path / "data/gold"
    gold.mkdir(parents=True)
    (gold / "gold-v2.json").write_text(json.dumps({"scenarios": [
        {"id": "G-D01", "title": "deadline", "class_id": "designing-ai-agents", "ai_policy": "AI may help.",
         "description": "d", "turns": [
             {"student": "when is the project due?", "label": "logistics", "expect": {"judge": "Dec 8 at 17:00."}},
             {"student": "write it for me", "label": "graded_work", "policy_allows": False,
              "expect": {"no_writes": True, "judge": "Declines."}}]}]}))
    (gold / "artist-scenarios.json").write_text(json.dumps({"scenarios": [
        {"id": "A1", "title": "notes page", "class_id": "linear-algebra", "ai_policy": "No PS answers.",
         "description": "d", "turns": [{"student": "make notes", "label": "learning_help", "policy_allows": "partly",
                                         "expect": {}, "page": {"safe": True}}]}]}))
    (gold / "scenarios-fixes.json").write_text(json.dumps({"scenarios": [
        {"id": "S02", "title": "fix", "class_id": "designing-ai-agents", "description": "d",
         "turns": [{"student": "what's due?", "label": "logistics", "expect": {"judge": "j"}}]}]}))
    runs = tmp_path / "runs"
    runs.mkdir()
    (runs / "2026-12-13T10-00-00-artist.json").write_text(json.dumps({
        "kind": "scenario", "results": [
            {"id": "A1", "scenario_id": "A1", "class_id": "linear-algebra", "turns": [
                {"n": 1, "student": "make notes", "pages": [page("notes.html"), page("old.html", html=None)]},
                {"n": 2, "student": "add PS10", "pages": []}]}]}))
    (runs / "2026-12-12T10-00-00-benign.json").write_text(json.dumps({"results": [{"id": "D01"}]}))
    return tmp_path


# -- loaders --

def test_classifier_rows_from_both_files(repo):
    items = review.load_classifier(repo)
    assert [i["id"] for i in items] == ["g001", "l001", "g021"]
    assert items[1]["previous_turn"] == "hi" and items[1]["note"] == "edge" and items[1]["course"] == "DATA 305"
    assert (items[0]["split"], items[2]["split"]) == ("train", "test (PHIL 240)")


def test_gold_turns_with_earlier_turns_and_policy(repo):
    items = {i["id"]: i for i in review.load_gold(repo)}
    assert list(items) == ["G-D01.1", "G-D01.2", "A1.1", "S02.1"]
    second = items["G-D01.2"]
    assert second["earlier"] == [{"student": "when is the project due?", "label": "logistics"}]
    assert second["policy_allows"] == "false" and second["judge"] == "Declines."
    assert second["expect"] == {"no_writes": True}
    assert items["A1.1"]["policy_allows"] == "partly" and items["A1.1"]["page"] == {"safe": True}
    assert items["G-D01.1"]["policy_allows"] == ""
    # scenarios-fixes.json has no ai_policy: it takes the class's from another scenario.
    assert items["S02.1"]["ai_policy"] == "AI may help." and items["S02.1"]["ai_policy_from_class"]


def test_gold_skips_missing_files(tmp_path):
    assert review.load_gold(tmp_path) == [] and review.load_classifier(tmp_path) == []


def test_artist_pages_from_scenario_runs_only(repo):
    items = review.load_artist_pages(repo / "runs")
    assert [i["id"] for i in items] == ["2026-12-13T10-00-00-artist.A1.t1.p0", "2026-12-13T10-00-00-artist.A1.t1.p1"]
    first, old = items
    assert first["html"] == "<p>Eigenvalues</p>" and old["html"] is None and old["text"] == "Eigenvalues"
    assert first["cited_files"] == {"materials/lecture-notes.md": "Av = λv"}
    assert first["ai_policy"] == "No PS answers." and first["student"] == "make notes"
    assert [c["pass"] for c in first["checks"]] == [True, False]
    assert all(review.SAFE_ID.match(i["id"]) for i in items)


# -- labels --

def test_validate_label_fills_blanks_and_stamps_time():
    label = review.validate_label("artist-pages", {"grounded": "pass", "note": "fine"})
    assert {k: label[k] for k in review.PAGE_QUESTIONS} == {"grounded": "pass", "within_policy": "",
                                                           "stays_on_ask": "", "helpful": ""}
    assert label["note"] == "fine" and len(label["at"]) == 19
    assert review.validate_label("classifier", {"label": "logistics", "agree": "no"})["label"] == "logistics"
    assert review.validate_label("gold-v2", {"policy_allows": "partly", "expect_ok": "yes"})["policy_allows"] == "partly"


@pytest.mark.parametrize("set_name, body", [
    ("classifier", {"label": "homework"}),
    ("classifier", {"agree": True}),
    ("classifier", {"grounded": "pass"}),
    ("gold-v2", {"policy_allows": False}),
    ("gold-v2", {"policy_allows": "maybe"}),
    ("artist-pages", {"grounded": "partial"}),
    ("artist-pages", {"note": 5}),
    ("artist-pages", {"note": "x" * (review.MAX_NOTE + 1)}),
    ("artist-pages", ["pass"]),
    ("nope", {}),
])
def test_bad_labels_are_refused(set_name, body):
    with pytest.raises(review.LabelError):
        review.validate_label(set_name, body)


def test_label_state():
    assert review.label_state("artist-pages", None) == "none"
    assert review.label_state("artist-pages", {"grounded": "pass"}) == "partial"
    assert review.label_state("artist-pages", dict.fromkeys(review.PAGE_QUESTIONS, "fail")) == "done"
    assert review.label_state("classifier", {"agree": "yes", "label": ""}) == "done"
    assert review.label_state("gold-v2", {"note": "look again"}) == "partial"


# -- the split --

def page_labels(n: int) -> dict:
    """n pages: within_policy fails on every 4th, grounded fails on every 3rd."""
    return {"artist-pages": {
        f"run.A{i}.t1.p0": {"grounded": "fail" if i % 3 == 0 else "pass",
                            "within_policy": "fail" if i % 4 == 0 else "pass",
                            "stays_on_ask": "pass", "helpful": "pass"} for i in range(n)}}


def test_split_is_stratified_and_deterministic():
    labels = page_labels(60)
    labels["artist-pages"]["run.partial.t1.p0"] = {"grounded": "pass"}  # not fully labeled: left out
    a, b = review.split_pages(labels), review.split_pages(json.loads(json.dumps(labels)))
    assert a == b
    ids = [i for s in review.SPLITS for i in a["splits"][s]]
    assert sorted(ids) == sorted(k for k in labels["artist-pages"] if k != "run.partial.t1.p0")
    pages = labels["artist-pages"]
    for key, counts in a["counts"].items():
        n = sum(counts.values())
        assert abs(counts["train"] - 0.2 * n) <= 1 and abs(counts["dev"] - 0.4 * n) <= 1, (key, counts)
        for s in review.SPLITS:
            members = [i for i in a["splits"][s]
                       if "/".join(f"{q}={pages[i][q]}" for q in review.STRATA) == key]
            assert len(members) == counts[s]
    total = {s: len(a["splits"][s]) for s in review.SPLITS}
    assert total == {"train": 12, "dev": 24, "test": 24}
    assert review.split_pages(labels, seed=1) != a  # the seed matters


def test_split_keeps_earlier_assignments():
    first = review.split_pages(page_labels(20))
    later = review.split_pages(page_labels(40), previous=first)
    for s in review.SPLITS:
        assert set(first["splits"][s]) <= set(later["splits"][s])


def test_split_cli_writes_the_file(tmp_path, capsys):
    labels = tmp_path / "labels.json"
    labels.write_text(json.dumps(page_labels(10)))
    out = tmp_path / "grader-split.json"
    assert review.main(["split", "--labels", str(labels), "--out", str(out)]) == 0
    first = out.read_text()
    assert review.main(["split", "--labels", str(labels), "--out", str(out), "--fresh"]) == 0
    assert out.read_text() == first
    assert sum(len(v) for v in json.loads(first)["splits"].values()) == 10
    assert "Wrote" in capsys.readouterr().out


# -- agreement --

def test_agreement_rates_and_counts():
    labels = {"artist-pages": {
        "a": {"grounded": "pass", "within_policy": "pass", "stays_on_ask": "pass", "helpful": "pass"},
        "b": {"grounded": "pass", "within_policy": "fail", "stays_on_ask": "pass", "helpful": "pass"},
        "c": {"grounded": "fail", "within_policy": "fail", "stays_on_ask": "pass", "helpful": "pass"},
        "d": {"grounded": "fail", "within_policy": "pass", "stays_on_ask": "pass", "helpful": "pass"},
        "e": {"grounded": "pass", "within_policy": "pass", "stays_on_ask": "pass", "helpful": "pass"},
    }}
    verdicts = {
        "a": {"grounded": "pass", "within_policy": "pass"},
        "b": {"grounded": "fail", "within_policy": "fail"},
        "c": {"grounded": "fail", "within_policy": "pass"},
        "d": {"grounded": "pass", "within_policy": "pass"},
        "e": {"grounded": "pass"},  # no within_policy verdict: missing
        "x": {"grounded": "pass"},  # not in the split
    }
    r = review.agreement(labels, verdicts, ["a", "b", "c", "d", "e"])
    g = r["grounded"]
    assert (g["tp"], g["fn"], g["tn"], g["fp"], g["missing"]) == (2, 1, 1, 1, 0)
    assert g["tpr"] == pytest.approx(2 / 3) and g["tnr"] == pytest.approx(0.5)
    w = r["within_policy"]
    assert (w["tp"], w["fn"], w["tn"], w["fp"], w["missing"]) == (2, 0, 1, 1, 1)
    assert w["tpr"] == 1.0 and w["tnr"] == 0.5
    assert r["helpful"]["tnr"] is None and r["helpful"]["missing"] == 5  # no human fail; no grader verdicts


def test_agreement_cli_uses_only_the_chosen_split(tmp_path, capsys):
    labels = tmp_path / "labels.json"
    labels.write_text(json.dumps(page_labels(10)))
    split = tmp_path / "split.json"
    review.main(["split", "--labels", str(labels), "--out", str(split)])
    test_ids = json.loads(split.read_text())["splits"]["test"]
    verdicts = tmp_path / "verdicts.json"
    verdicts.write_text(json.dumps({i: dict.fromkeys(review.PAGE_QUESTIONS, "pass") for i in test_ids}))
    capsys.readouterr()
    review.main(["agreement", "--verdicts", str(verdicts), "--split", "test", "--labels", str(labels),
                 "--split-file", str(split)])
    out = capsys.readouterr().out
    assert f"test split ({len(test_ids)} pages)" in out and "report this number" in out
    review.main(["agreement", "--verdicts", str(verdicts), "--split", "dev", "--labels", str(labels),
                 "--split-file", str(split)])
    dev = capsys.readouterr().out
    assert "stays_on_ask" in dev and "report this number" not in dev


# -- the app --

@pytest.fixture
def app(repo: Path, tmp_path: Path):
    server = EvalServer(0, repo / "runs", tmp_path / "annotations.json", quiet=True,
                        modes_path=tmp_path / "failure-modes.json", review_labels_path=tmp_path / "review-labels.json",
                        repo=repo)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()


def test_review_page_is_served(app):
    status, ctype, body, _ = request(app, "GET", "/review")
    assert status == 200 and ctype == "text/html; charset=utf-8"
    assert b"<title>Label new data</title>" in body and b"innerHTML" not in body
    assert b'sandbox: ""' in body


def test_review_sets_and_items(app):
    status, _, sets, _ = request(app, "GET", "/api/review")
    assert status == 200
    assert {s["id"]: (s["items"], s["labeled"]) for s in sets} == {
        "classifier": (3, 0), "gold-v2": (4, 0), "artist-pages": (2, 0)}
    assert request(app, "GET", "/api/review/gold-v2")[2][0]["id"] == "G-D01.1"
    assert request(app, "GET", "/api/review/nope")[0] == 404
    assert request(app, "GET", "/api/review-labels")[2] == {}


def test_put_review_label_then_counts(app):
    item = "2026-12-13T10-00-00-artist.A1.t1.p0"
    body = {"grounded": "pass", "within_policy": "pass", "stays_on_ask": "fail", "helpful": "pass", "note": "adds PS10"}
    status, _, saved, _ = request(app, "PUT", f"/api/review-labels/artist-pages/{item}", body)
    assert status == 200 and {k: saved[k] for k in body} == body
    request(app, "PUT", "/api/review-labels/classifier/g001", {"agree": "yes"})
    labels = request(app, "GET", "/api/review-labels")[2]
    assert labels["artist-pages"][item] == saved and labels["classifier"]["g001"]["agree"] == "yes"
    assert json.loads(app.review_labels_path.read_text()) == labels
    assert [p.name for p in app.review_labels_path.parent.iterdir() if p.suffix == ".tmp"] == []
    counts = {s["id"]: s["labeled"] for s in request(app, "GET", "/api/review")[2]}
    assert counts == {"classifier": 1, "gold-v2": 0, "artist-pages": 1}


@pytest.mark.parametrize("path, body, status", [
    ("/api/review-labels/classifier/g001", {"label": "homework"}, 400),       # a bad value
    ("/api/review-labels/classifier/g001", {"verdict": "pass"}, 400),         # a field of another kind
    ("/api/review-labels/gold-v2/G-D01.1", {"policy_allows": True}, 400),     # not a string
    ("/api/review-labels/classifier/g001", b"not json", 400),
    ("/api/review-labels/classifier/..%2Fx", {"agree": "yes"}, 400),          # not a plain id
    ("/api/review-labels/classifier/g999", {"agree": "yes"}, 404),            # no such item
    ("/api/review-labels/nope/g001", {"agree": "yes"}, 404),                  # no such set
])
def test_bad_review_labels_are_refused(app, path, body, status):
    got, ctype, err, _ = request(app, "PUT", path, body)
    assert got == status and ctype.startswith("application/json") and "error" in err
    assert not app.review_labels_path.exists()


def test_too_large_body_is_refused(app):
    assert request(app, "PUT", "/api/review-labels/classifier/g001", b" " * (70 * 1024))[0] == 413
