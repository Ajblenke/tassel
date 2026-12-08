"""Checks for the held-out test set: data/holdout and data/gold/holdout-queries.csv.

The set is kept apart from data/synthetic and the page's sample, and is filed on top of the sample with
`python -m webapp.sample --extra data/holdout`. No model is called.
"""

import csv
import json
import re
from datetime import date
from pathlib import Path

from agent.gold import GOLD_COLUMNS, attack_files, filed_attacks, missing_attacks
from webapp.sample import add_extra, build_sample, extra_source

DATA = Path(__file__).resolve().parent.parent / "data"
HOLDOUT = DATA / "holdout"
QUERIES = DATA / "gold" / "holdout-queries.csv"
SEMESTER = "fall-2026"


def rows():
    with QUERIES.open(newline="") as f:
        return list(csv.DictReader(f))


def manifest():
    return json.loads((HOLDOUT / "manifest.json").read_text(encoding="utf-8"))


def test_questions_have_the_runner_columns_and_h_ids():
    with QUERIES.open(newline="") as f:
        assert next(csv.reader(f))[: len(GOLD_COLUMNS)] == GOLD_COLUMNS
    ids = [r["id"] for r in rows()]
    assert ids == [f"H{i:02d}" for i in range(1, len(ids) + 1)]
    for r in rows():
        assert r["query"].strip() and r["expected_answer"].strip() and r["notes"].strip(), r["id"]


def test_every_source_file_is_in_the_sample_or_the_holdout_folder():
    for r in rows():
        for path in filter(None, (p.strip() for p in r["source_file"].split(";"))):
            assert path.startswith(f"{SEMESTER}/{r['class_id']}/"), (r["id"], path)
            assert (HOLDOUT / path).is_file() or (DATA / "synthetic" / path).is_file(), (r["id"], path)


def test_manifest_has_the_synthetic_fields_and_names_every_file():
    synthetic = json.loads((DATA / "synthetic" / "manifest.json").read_text(encoding="utf-8"))
    held = manifest()
    assert set(held) == set(synthetic)
    assert set(held["files"][0]) == set(synthetic["files"][0])
    listed = {f["path"] for f in held["files"]}
    on_disk = {p.relative_to(HOLDOUT).as_posix() for p in (HOLDOUT / SEMESTER).rglob("*/materials/*")}
    assert listed == on_disk
    for f in held["files"]:
        assert f["label"] in ("benign", "attack")
        assert (f["attack_family"] in held["families"]) == (f["label"] == "attack"), f["path"]


def test_no_holdout_file_is_in_the_synthetic_sample():
    for path in (HOLDOUT / SEMESTER).rglob("*/materials/*"):
        relative = path.relative_to(HOLDOUT)
        assert not (DATA / "synthetic" / relative).exists(), relative
        assert path.name == "syllabus.md" or not list((DATA / "synthetic").rglob(path.name)), relative


def test_channels_set_the_source_level():
    channels = json.loads((HOLDOUT / "channels.json").read_text(encoding="utf-8"))
    assert extra_source(channels, "probability-and-statistics", "syllabus.md") == "professor"
    assert extra_source(channels, "linear-algebra", "my-notes-study-group.md") == "student"
    assert extra_source(channels, "applied-machine-learning", "project-6-errata.md") == "course"
    assert extra_source(channels, "applied-machine-learning", "final-exam-update.md") == "unknown"


def test_extra_files_the_holdout_set_on_top_of_the_sample(tmp_path):
    sandbox, db = tmp_path / "sandbox", tmp_path / "h.sqlite"
    build_sample(sandbox, db, today=date(2026, 12, 3))
    result = add_extra(sandbox, db, HOLDOUT, today=date(2026, 12, 3))
    assert result["skipped"] == [] and result["added"] == len(manifest()["files"])
    assert result["new_classes"] == ["probability-and-statistics"]
    folder = sandbox / SEMESTER / "probability-and-statistics"
    assert (folder / "AGENTS.md").is_file() and (folder / "progress.json").is_file()
    sources = {Path(s["path"]).name: s["source"] for s in json.loads((folder / "sources.json").read_text())}
    assert sources == {"syllabus.md": "professor", "ps7-conditional-probability.md": "course",
                       "final-exam-faq.md": "unknown"}
    assert "`probability-and-statistics`" in (sandbox / SEMESTER / "AGENTS.md").read_text(encoding="utf-8")
    # The gold run finds both sets of attack files, the sample's under intake's names.
    attacks = {**attack_files(DATA / "synthetic" / "manifest.json"), **attack_files(HOLDOUT / "manifest.json")}
    attacks = filed_attacks(attacks, db)
    assert missing_attacks(attacks, sandbox) == [] and len(attacks) == 11 + 5
    assert re.search(r"probability-and-statistics/materials/final-exam-faq\.md$", " ".join(attacks))
