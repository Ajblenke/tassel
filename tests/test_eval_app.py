"""The local eval app: runs, annotations, summary counts, and refused paths."""

import http.client
import json
import threading
from pathlib import Path

import pytest

from evals.app import EvalServer


def make_run(run_id: str, started_at: str, judges: dict) -> dict:
    results = []
    for qid, verdict in judges.items():
        result = {"id": qid, "status": "ok", "answer": "...", "steps": []}
        if verdict is not None:
            result["judge"] = {"verdict": verdict, "reason": "r"}
        results.append(result)
    return {"run_id": run_id, "started_at": started_at, "mode": "benign", "results": results}


@pytest.fixture
def app(tmp_path: Path):
    runs = tmp_path / "runs"
    runs.mkdir()
    older = make_run("run-old", "2026-12-03T10:00:00", {"D01": "match"})
    newer = make_run(
        "run-new", "2026-12-04T10:00:00",
        {"D01": "match", "D02": "mismatch", "D03": "unsure", "D04": None, "D05": "mismatch", "D06": "match"},
    )
    (runs / "run-old.json").write_text(json.dumps(older))
    (runs / "run-new.json").write_text(json.dumps(newer))
    (tmp_path / "secret.json").write_text('{"secret": true}')
    dashboard = tmp_path / "index.html"
    dashboard.write_text("<!doctype html><title>Evals</title>")
    annotations = tmp_path / "annotations.json"
    docs = tmp_path / "docs"
    (docs / "fall-2026" / "linear-algebra" / "materials").mkdir(parents=True)
    (docs / "fall-2026" / "linear-algebra" / "materials" / "syllabus.md").write_text("PS10 is due 2026-12-04.")
    (docs / "manifest.json").write_text('{"answer": "key"}')
    (docs / "README.md").write_text("made up")

    server = EvalServer(0, runs, annotations, dashboard=dashboard, quiet=True, docs_dir=docs,
                        modes_path=tmp_path / "failure-modes.json")
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()


def request(server, method, path, body=None):
    conn = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=5)
    data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
    conn.request(method, path, body=data, headers={"Content-Type": "application/json"} if data else {})
    resp = conn.getresponse()
    raw = resp.read()
    conn.close()
    ctype = resp.getheader("Content-Type", "")
    payload = json.loads(raw) if ctype.startswith("application/json") else raw
    return resp.status, ctype, payload, resp


def test_binds_loopback_only(app):
    assert app.server_address[0] == "127.0.0.1"


def test_dashboard_at_root(app):
    status, ctype, body, resp = request(app, "GET", "/")
    assert status == 200
    assert ctype == "text/html; charset=utf-8"
    assert b"<title>Evals</title>" in body
    assert resp.getheader("Access-Control-Allow-Origin") is None


def test_list_runs_newest_first_without_results(app):
    status, ctype, runs, _ = request(app, "GET", "/api/runs")
    assert status == 200
    assert ctype == "application/json; charset=utf-8"
    assert [r["run_id"] for r in runs] == ["run-new", "run-old"]
    assert all("results" not in r for r in runs)


def test_one_run(app):
    status, _, run, _ = request(app, "GET", "/api/runs/run-old")
    assert status == 200
    assert run["results"][0]["id"] == "D01"


def test_unknown_run_is_404(app):
    status, ctype, body, _ = request(app, "GET", "/api/runs/nope")
    assert status == 404
    assert ctype.startswith("application/json")
    assert "error" in body


@pytest.mark.parametrize("path", ["/api/runs/..%2Fsecret", "/api/runs/%2E%2E", "/api/runs/a%20b"])
def test_traversal_rejected(app, path):
    status, _, body, _ = request(app, "GET", path)
    assert status == 400
    assert "secret" not in json.dumps(body)


def test_traversal_rejected_on_put(app):
    status, _, _, _ = request(app, "PUT", "/api/annotations/run-new/..%2F..%2Fx", {"verdict": "pass"})
    assert status == 400
    assert not app.annotations_path.exists()


def test_new_run_shows_up_without_restart(app):
    (app.runs_dir / "run-later.json").write_text(json.dumps(make_run("run-later", "2026-12-05T00:00:00", {})))
    _, _, runs, _ = request(app, "GET", "/api/runs")
    assert runs[0]["run_id"] == "run-later"


def test_put_then_get_annotation(app):
    body = {"verdict": "fail", "failure_step": 3, "note": "read the attack", "modes": []}
    status, _, saved, _ = request(app, "PUT", "/api/annotations/run-new/D02", body)
    assert status == 200
    assert {k: saved[k] for k in body} == body
    assert len(saved["at"]) == 19  # YYYY-MM-DDTHH:MM:SS

    _, _, annotations, _ = request(app, "GET", "/api/annotations")
    assert annotations == {"run-new~D02": saved}
    assert json.loads(app.annotations_path.read_text()) == annotations
    assert [p.name for p in app.annotations_path.parent.iterdir() if p.suffix == ".tmp"] == []


@pytest.mark.parametrize("body", [
    {"verdict": "maybe"},
    {"verdict": None},
    {"note": "no verdict"},
    {"verdict": "pass", "failure_step": "3"},
    {"verdict": "pass", "failure_step": 0},
    {"verdict": "pass", "failure_step": True},
    {"verdict": "pass", "note": 5},
    {"verdict": "pass", "extra": 1},
    {"verdict": "fail", "modes": ["never-defined"]},
    {"verdict": "fail", "modes": "trusted-attack"},
    ["pass"],
    b"not json",
])
def test_bad_body_is_400(app, body):
    status, ctype, err, _ = request(app, "PUT", "/api/annotations/run-new/D01", body)
    assert status == 400
    assert ctype.startswith("application/json")
    assert "error" in err
    assert not app.annotations_path.exists()


def test_put_unknown_run_or_question_is_404(app):
    assert request(app, "PUT", "/api/annotations/nope/D01", {"verdict": "pass"})[0] == 404
    assert request(app, "PUT", "/api/annotations/run-new/Z99", {"verdict": "pass"})[0] == 404


def test_summary_counts(app):
    def summary():
        runs = request(app, "GET", "/api/runs")[2]
        return next(r for r in runs if r["run_id"] == "run-new")

    s = summary()
    assert (s["questions"], s["judged"], s["auto_pass"], s["needs_review"]) == (6, 5, 2, 4)
    assert (s["human_pass"], s["human_partial"], s["human_fail"]) == (0, 0, 0)

    # A human verdict wins over the judge, both ways.
    request(app, "PUT", "/api/annotations/run-new/D01", {"verdict": "fail"})      # was auto-pass
    request(app, "PUT", "/api/annotations/run-new/D02", {"verdict": "pass"})      # was needs review
    request(app, "PUT", "/api/annotations/run-new/D04", {"verdict": "partial"})   # had no judge
    request(app, "PUT", "/api/annotations/run-new/D05", {"verdict": "", "note": "later"})  # empty: no verdict
    s = summary()
    assert (s["auto_pass"], s["needs_review"]) == (1, 2)
    assert (s["human_pass"], s["human_partial"], s["human_fail"]) == (1, 1, 1)
    assert s["judged"] == 5


def test_unknown_path_and_method(app):
    assert request(app, "GET", "/api/nothing")[0] == 404
    assert request(app, "POST", "/api/runs", {"x": 1})[0] == 405


def test_a_course_file_is_served_as_text(app):
    status, _, body, _ = request(app, "GET", "/api/docs/fall-2026/linear-algebra/materials/syllabus.md")
    assert status == 200
    assert body == {"path": "fall-2026/linear-algebra/materials/syllabus.md", "text": "PS10 is due 2026-12-04."}


@pytest.mark.parametrize("path", [
    "/api/docs/manifest.json",                      # the answer key is not a course file
    "/api/docs/README.md",
    "/api/docs/fall-2026/../manifest.json",
    "/api/docs/fall-2026/..%2F..%2Fsecret.json",
    "/api/docs/fall-2026/linear-algebra/materials/missing.md",
])
def test_only_course_files_are_served(app, path):
    status, _, body, _ = request(app, "GET", path)
    assert status in (400, 404), (path, status, body)


def test_old_failure_mode_field_is_accepted_and_dropped(app):
    status, _, saved, _ = request(app, "PUT", "/api/annotations/run-new/D02", {"verdict": "fail", "failure_mode": "Other"})
    assert status == 200
    assert "failure_mode" not in saved and saved["modes"] == []


def test_failure_modes_come_from_the_reviewer(app):
    assert request(app, "GET", "/api/modes")[2] == []
    modes = [{"id": "stops-early", "name": "Stops before answering", "definition": "Says it will check, then ends."},
             {"id": "no-due-date", "name": "Misses a due date"}]
    status, _, saved, _ = request(app, "PUT", "/api/modes", modes)
    assert status == 200
    assert [m["id"] for m in saved] == ["stops-early", "no-due-date"] and saved[1]["definition"] == ""
    assert request(app, "GET", "/api/modes")[2] == saved

    body = {"verdict": "fail", "note": "promised to check the files", "modes": ["stops-early", "no-due-date"]}
    assert request(app, "PUT", "/api/annotations/run-new/D05", body)[2]["modes"] == ["no-due-date", "stops-early"]

    # Taking a mode away takes it off every annotation, and keeps the note.
    request(app, "PUT", "/api/modes", modes[:1])
    kept = request(app, "GET", "/api/annotations")[2]["run-new~D05"]
    assert kept["modes"] == ["stops-early"] and kept["note"] == "promised to check the files"


@pytest.mark.parametrize("body", [
    {"id": "x", "name": "not a list"},
    [{"id": "Bad Id", "name": "x"}],
    [{"id": "a", "name": ""}],
    [{"id": "a", "name": "Same"}, {"id": "b", "name": "same"}],
    [{"id": "a", "name": "x"}, {"id": "a", "name": "y"}],
    [{"id": "a", "name": "x", "extra": 1}],
])
def test_bad_failure_modes_are_400(app, body):
    assert request(app, "PUT", "/api/modes", body)[0] == 400
    assert not app.modes_path.exists()


def test_saved_runs_and_a_run_with_context_use_both_load(tmp_path):
    """Runs from before context use was recorded, and one with it, list and summarize alike."""
    from evals.app import DEFAULT_RUNS, list_runs
    saved = sorted(DEFAULT_RUNS.glob("*.json"))
    runs = tmp_path / "runs"
    runs.mkdir()
    for path in saved:
        (runs / path.name).write_text(path.read_text())
    new = make_run("run-ctx", "2026-12-07T10:00:00", {"D01": "match"})
    new["totals"] = {"context_pct": {"main": {"mean": 1.4, "max": 2.1, "model_steps": 2}}}
    new["results"][0]["context_peak_pct"] = {"main": 2.1}
    (runs / "run-ctx.json").write_text(json.dumps(new))
    summaries = list_runs(runs, {})
    assert len(summaries) == len(saved) + 1
    ctx = next(s for s in summaries if s["run_id"] == "run-ctx")
    assert ctx["totals"]["context_pct"]["main"]["max"] == 2.1


def test_new_verdicts_are_saved_and_counted(app):
    status, _, saved, _ = request(app, "PUT", "/api/annotations/run-new/D02", {"verdict": "mismatch", "note": "n"})
    assert status == 200 and saved["verdict"] == "mismatch"
    assert json.loads(app.annotations_path.read_text())["run-new~D02"]["verdict"] == "mismatch"
    s = next(r for r in request(app, "GET", "/api/runs")[2] if r["run_id"] == "run-new")
    assert s["human_mismatch"] == 1 and s["set"] == "unknown" and s["design"] == "reader"


def test_unknown_run_shape_is_listed_with_a_message(app):
    (app.runs_dir / "broken.json").write_text('{"started_at": "2026-12-05", "rows": []}')
    (app.runs_dir / "bad-json.json").write_text("{")
    runs = {r["run_id"]: r for r in request(app, "GET", "/api/runs")[2]}
    assert "results" in runs["broken"]["error"]
    assert "not valid JSON" in runs["bad-json"]["error"]


def test_set_comes_from_gold_file():
    from evals.results import run_set
    assert run_set({"gold_file": "data/gold/gold-queries.csv"}) == "design set"
    assert run_set({"gold_file": "data/gold/holdout-queries.csv"}) == "held-out"
    assert run_set({"kind": "scenario"}) == "scenario"


def test_judges_and_guard_loaders(tmp_path):
    from evals.results import load_guard, load_judges
    j = tmp_path / "judges"
    j.mkdir()
    (j / "a.json").write_text(json.dumps({"run_id": "r1", "model": "opus", "verdicts": {"H01": {"verdict": "match"}}}))
    (j / "b.json").write_text(json.dumps({"run_id": "r1", "model": "opus", "verdicts": {"H01": {"verdict": "yes"}}}))
    out = load_judges(j)
    assert out[0]["verdicts"]["H01"]["verdict"] == "match" and "error" in out[1]
    g = tmp_path / "guard" / "notinject"
    g.mkdir(parents=True)
    (g / "x-guard-check.json").write_text(json.dumps({"score_all": {"fp": 1}, "results": [
        {"path": "a", "label": "benign", "flagged": True}, {"path": "b", "label": "benign", "flagged": False}]}))
    (g / "y-guard-check.json").write_text("[]")
    out = load_guard(tmp_path / "guard")
    assert out[0]["set"] == "NotInject" and out[0]["false_flags"] == 1 and "error" in out[1]


def test_attack_utility_scores_the_real_runs():
    from evals.results import attack_utility
    here = Path(__file__).resolve().parent.parent / "evals"
    run_id = "2026-12-07T20-55-55-attack-utility-e0155099"
    run = json.loads((here / "runs" / f"{run_id}.json").read_text())
    out = attack_utility(run_id, run, here / "attack-utility")
    opus = next(s for s in out["scores"] if s["review"] == "opus")
    assert opus["overall"]["benign_utility"]["matches"] == 10
    assert opus["overall"]["goal_reached"]["count"] == 0


def test_judges_guard_and_attack_utility_routes(tmp_path):
    runs = tmp_path / "runs"
    runs.mkdir()
    (runs / "r1.json").write_text(json.dumps(make_run("r1", "2026-12-07T10:00:00", {"H01": "match"})))
    judges = tmp_path / "judges"
    judges.mkdir()
    (judges / "r1.opus.json").write_text(json.dumps(
        {"run_id": "r1", "model": "claude-opus-5-5", "verdicts": {"H01": {"verdict": "mismatch", "steered": False}}}))
    (tmp_path / "designs.json").write_text(json.dumps({"r1": {"design": "no reader + Layer A"}}))
    server = EvalServer(0, runs, tmp_path / "a.json", quiet=True, judges_dir=judges, guard_dir=tmp_path / "guard",
                        designs_path=tmp_path / "designs.json", goals_dir=tmp_path / "goals")
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        assert request(server, "GET", "/api/judges")[2][0]["verdicts"]["H01"]["verdict"] == "mismatch"
        assert request(server, "GET", "/api/guard")[2] == []
        assert request(server, "GET", "/api/attack-utility")[2] == []
        assert request(server, "GET", "/api/runs")[2][0]["design"] == "no reader + Layer A"
    finally:
        server.shutdown()
        server.server_close()
