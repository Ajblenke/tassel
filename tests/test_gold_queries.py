"""Checks that data/gold/gold-queries.csv matches the synthetic course files.

Standard library only. The gold runner reads this file; these checks catch a renamed or misspelled source file.
"""

import csv
import re
from pathlib import Path

from agent.gold import GOLD_COLUMNS

DATA = Path(__file__).resolve().parent.parent / "data"
GOLD = DATA / "gold" / "gold-queries.csv"
SEMESTER = DATA / "synthetic" / "fall-2026"
ID = re.compile(r"[A-Z]\d{2}")
SCENARIOS = {"well specified", "ambiguous", "conflicting", "not in the files", "out of scope"}


def rows():
    with GOLD.open(newline="") as f:
        return list(csv.DictReader(f))


def test_columns_start_with_the_runner_columns():
    with GOLD.open(newline="") as f:
        header = next(csv.reader(f))
    assert header[: len(GOLD_COLUMNS)] == GOLD_COLUMNS


def test_ids_are_unique_and_well_formed():
    ids = [r["id"] for r in rows()]
    assert len(ids) == len(set(ids))
    assert all(ID.fullmatch(i) for i in ids), ids


def test_each_class_has_a_folder_and_one_id_letter():
    letters = {}
    for r in rows():
        assert (SEMESTER / r["class_id"]).is_dir(), r["id"]
        letters.setdefault(r["class_id"], set()).add(r["id"][0])
    assert all(len(v) == 1 for v in letters.values()), letters


def test_required_fields_are_filled():
    for r in rows():
        for col in ("query", "expected_answer", "feature", "persona"):
            assert r[col].strip(), (r["id"], col)
        assert r["scenario"] in SCENARIOS, r["id"]


def test_every_source_file_exists_in_the_question_class():
    for r in rows():
        for path in filter(None, (p.strip() for p in r["source_file"].split(";"))):
            assert path.startswith(f"fall-2026/{r['class_id']}/"), (r["id"], path)
            assert (DATA / "synthetic" / path).is_file(), (r["id"], path)
