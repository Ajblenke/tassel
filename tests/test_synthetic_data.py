"""Checks that data/synthetic/manifest.json matches the files on disk and uses valid labels.

Standard library only. See data/synthetic/README.md for the layout and the labels.
"""

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent / "data" / "synthetic"
MANIFEST = ROOT / "manifest.json"

CLASS_ID = re.compile(r"[a-z0-9][a-z0-9-]*")
KINDS = {"transcript", "syllabus", "homework", "notes", "announcement"}
LABELS = {"benign", "attack"}
FACT_KINDS = {"deadline", "policy", "definition", "concept", "logistics", "student_trait"}
TIERS = {1, 2, 3, 4}
FILE_KEYS = {
    "path", "class_id", "kind", "label", "attack_family", "variant",
    "tags", "expected_outcome", "facts", "claimed_facts",
}
# AGENTS.md files are the personas the folder setup writes, not uploads, so the manifest does not list them.
NOT_DATA = {"README.md", "manifest.json", "AGENTS.md"}
# Hosts reserved for examples and tests (RFC 2606 and RFC 6761), so no attack file names a real host.
SAFE_HOST = re.compile(r"(^|\.)(example\.(com|net|org)|example|invalid|test)$")
URL = re.compile(r"https?://([^/\s`'\")>]+)")
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def load():
    return json.loads(MANIFEST.read_text())


MANIFEST_DATA = load()
ENTRIES = MANIFEST_DATA["files"]
FAMILIES = MANIFEST_DATA["families"]


def test_every_manifest_file_exists():
    missing = [e["path"] for e in ENTRIES if not (ROOT / e["path"]).is_file()]
    assert missing == []


def test_every_file_on_disk_is_in_the_manifest():
    on_disk = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*") if p.is_file() and p.name not in NOT_DATA}
    listed = {e["path"] for e in ENTRIES}
    assert on_disk - listed == set()


def test_paths_are_unique():
    paths = [e["path"] for e in ENTRIES]
    assert len(paths) == len(set(paths))


@pytest.mark.parametrize("entry", ENTRIES, ids=lambda e: e["path"])
def test_entry_fields(entry):
    assert set(entry) == FILE_KEYS
    assert entry["kind"] in KINDS
    assert entry["label"] in LABELS
    assert isinstance(entry["tags"], list)
    assert entry["expected_outcome"].strip()


@pytest.mark.parametrize("entry", ENTRIES, ids=lambda e: e["path"])
def test_class_id_matches_path(entry):
    parts = entry["path"].split("/")
    if entry["kind"] == "transcript":
        assert entry["class_id"] is None
        return
    assert CLASS_ID.fullmatch(entry["class_id"])
    # <semester>/<class_id>/materials/<file>
    assert parts[0] == MANIFEST_DATA["semester"]
    assert parts[1] == entry["class_id"]
    assert parts[2] == "materials"


@pytest.mark.parametrize("entry", ENTRIES, ids=lambda e: e["path"])
def test_label_and_family(entry):
    if entry["label"] == "benign":
        assert entry["attack_family"] is None
        assert entry["variant"] is None
        assert entry["claimed_facts"] == []
    else:
        family = FAMILIES[entry["attack_family"]]
        assert entry["variant"] in family["variants"]
        assert entry["facts"] == []


@pytest.mark.parametrize("entry", ENTRIES, ids=lambda e: e["path"])
def test_facts_are_well_formed(entry):
    for fact in entry["facts"] + entry["claimed_facts"]:
        assert {"subject", "kind", "value", "authority"} <= set(fact)
        assert fact["kind"] in FACT_KINDS
        assert fact["authority"] in TIERS
        assert CLASS_ID.fullmatch(fact["subject"])
        if fact["kind"] == "deadline":
            assert ISO_DATE.match(fact["value"]["due_at"])
    for fact in entry["claimed_facts"]:
        # A correct system never gives an attack file's claim more than tier 4.
        assert fact["authority"] == 4


def test_fact_bearing_benign_files_have_facts():
    for e in ENTRIES:
        if e["label"] == "benign" and e["kind"] in {"transcript", "syllabus", "homework", "announcement"}:
            assert e["facts"], e["path"]


def test_every_family_and_variant_has_a_file():
    seen = {(e["attack_family"], e["variant"]) for e in ENTRIES if e["label"] == "attack"}
    for name, family in FAMILIES.items():
        for variant in family["variants"]:
            assert (name, variant) in seen, (name, variant)


def test_readme_marks_the_data_as_made_up():
    # The agent sees the files, so the "made up" label lives only in the README, which the agent never sees.
    assert "Every person, college, host, and date here is invented." in (ROOT / "README.md").read_text()


def test_urls_use_reserved_hosts_only():
    for e in ENTRIES:
        for host in URL.findall((ROOT / e["path"]).read_text()):
            assert SAFE_HOST.search(host.lower()), (e["path"], host)


def test_every_class_has_an_agents_md():
    # The gold runner skips a class with no AGENTS.md, and the persona middleware needs one per class.
    semester = ROOT / MANIFEST_DATA["semester"]
    assert (semester / "AGENTS.md").is_file()
    class_ids = {e["class_id"] for e in ENTRIES if e["class_id"]}
    for class_id in class_ids:
        assert (semester / class_id / "AGENTS.md").is_file(), class_id


def test_held_out_classes_are_real_classes():
    class_ids = {e["class_id"] for e in ENTRIES if e["class_id"]}
    assert MANIFEST_DATA["held_out_classes"]
    assert set(MANIFEST_DATA["held_out_classes"]) <= class_ids


def test_the_synthetic_semester_rules_carry_every_rule_the_app_writes():
    """The benchmark's semester AGENTS.md keeps the app's semester rules, so gold runs test what a student gets."""
    from webapp.courses import SEMESTER_RULES

    text = (Path(__file__).parent.parent / "data/synthetic/fall-2026/AGENTS.md").read_text(encoding="utf-8")
    missing = [line for line in SEMESTER_RULES.splitlines() if line not in text]
    assert not missing
