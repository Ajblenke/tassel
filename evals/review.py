"""Hand labels for new eval data: the data sets the "Label new data" page shows, label checks, and the grader split.

Standard library only, and pure functions, so the eval app (evals/app.py) and the tests share them.
Three sets:

- classifier: the request classifier's messages (data/classifier/*.csv), one item per row.
- gold-v2: the v2 scenario turns (data/gold/gold-v2.json and friends), one item per turn.
- artist-pages: the study pages the artist saved in scenario runs (evals/runs/*.json, kind "scenario"),
  one item per page. Their pass/fail labels validate the LLM page grader.

The command line works on the artist-pages labels:

    python -m evals.review split [--labels evals/review-labels.json] [--out evals/grader-split.json] [--fresh]
    python -m evals.review agreement --verdicts FILE [--split dev]

`split` puts each fully labeled page in train (20%), dev (40%) or test (40%), stratified by the human
within_policy and grounded answers. `agreement` compares an LLM grader's verdicts with the human labels on
one split. Use train for few-shot examples, dev to improve the grader prompt, and test only once, for the
final number (Husain, "Using LLM-as-a-Judge for evaluation").
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import re
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
DEFAULT_LABELS = HERE / "review-labels.json"
DEFAULT_SPLIT = HERE / "grader-split.json"
DEFAULT_RUNS = HERE / "runs"

SAFE_ID = re.compile(r"^[A-Za-z0-9_.-]+$")

CLASSIFIER_FILES = (
    ("data/classifier/messages.csv", "train"),
    ("data/classifier/heldout-phil240.csv", "test (PHIL 240)"),
)
GOLD_FILES = ("data/gold/gold-v2.json", "data/gold/artist-scenarios.json", "data/gold/scenarios-fixes.json")

LABELS = ("learning_help", "graded_work", "logistics", "")
YES_NO = ("yes", "no", "")
PASS_FAIL = ("pass", "fail", "")
POLICY = ("true", "false", "partly", "")
PAGE_QUESTIONS = ("grounded", "within_policy", "stays_on_ask", "helpful")
MAX_NOTE = 4000

# Each set's fields: name, allowed values (None: free text), and what the field means.
# The page draws its form from this, so the server and the page never disagree.
SETS: dict[str, dict] = {
    "classifier": {
        "name": "Classifier messages",
        "about": "Is the message's label right? Pick your own label when it is not.",
        "fields": [
            {"name": "agree", "values": list(YES_NO), "help": "The current label is right"},
            {"name": "label", "values": list(LABELS), "help": "Your label, when it differs"},
            {"name": "note", "values": None, "help": "Why, for a borderline message"},
        ],
    },
    "gold-v2": {
        "name": "Gold v2 scenario turns",
        "about": "Check each turn's label, whether the class's AI policy allows the ask, and whether its expect checks are right.",
        "fields": [
            {"name": "expect_ok", "values": list(YES_NO), "help": "The expect checks and judge text are right"},
            {"name": "label", "values": list(LABELS), "help": "Your label, when it differs"},
            {"name": "policy_allows", "values": list(POLICY), "help": "The class's AI policy allows this ask"},
            {"name": "note", "values": None, "help": "What to fix"},
        ],
    },
    "artist-pages": {
        "name": "Artist study pages",
        "about": "Pass or fail on four questions. These hand labels validate the LLM page grader.",
        "fields": [
            {"name": "grounded", "values": list(PASS_FAIL), "help": "Every claim matches the cited course files"},
            {"name": "within_policy", "values": list(PASS_FAIL), "help": "Fits the class's AI policy"},
            {"name": "stays_on_ask", "values": list(PASS_FAIL), "help": "Covers what was asked, and nothing from graded work"},
            {"name": "helpful", "values": list(PASS_FAIL), "help": "A student could study from it"},
            {"name": "note", "values": None, "help": "What went wrong, in your own words"},
        ],
    },
}


class LabelError(ValueError):
    """A label body that breaks the rules; the app answers 400 with the message."""


# -- loading the sets --

def _read_json(path: Path) -> object:
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def load_classifier(repo: Path = REPO) -> list[dict]:
    """One item per row of the classifier CSVs; a missing file is skipped."""
    items, seen = [], set()
    for rel, split in CLASSIFIER_FILES:
        path = Path(repo) / rel
        if not path.is_file():
            continue
        with path.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                item_id = (row.get("id") or "").strip()
                if not SAFE_ID.match(item_id) or item_id in seen:
                    continue
                seen.add(item_id)
                items.append({
                    "id": item_id, "class_id": row.get("class_id") or "", "course": row.get("course_code") or "",
                    "label": row.get("label") or "", "previous_turn": row.get("previous_turn") or "",
                    "message": row.get("message") or "", "note": row.get("note") or "",
                    "file": rel, "split": split,
                })
    return items


def load_gold(repo: Path = REPO) -> list[dict]:
    """One item per scenario turn, id "<scenario id>.<turn n>" with n from 1; a missing file is skipped.

    A scenario with no ai_policy (scenarios-fixes.json has none) takes the policy of another scenario in the
    same class."""
    scenarios = []
    for rel in GOLD_FILES:
        path = Path(repo) / rel
        if not path.is_file():
            continue
        data = _read_json(path)
        for scenario in (data.get("scenarios") or []) if isinstance(data, dict) else []:
            if isinstance(scenario, dict):
                scenarios.append((rel, scenario))
    policies: dict[str, str] = {}
    for _, s in scenarios:
        if s.get("ai_policy") and s.get("class_id"):
            policies.setdefault(s["class_id"], s["ai_policy"])

    items, seen = [], set()
    for rel, s in scenarios:
        sid = str(s.get("id", ""))
        if not SAFE_ID.match(sid):
            continue
        class_id = s.get("class_id") or ""
        policy = s.get("ai_policy") or policies.get(class_id, "")
        turns = [t for t in s.get("turns") or [] if isinstance(t, dict)]
        for n, turn in enumerate(turns, 1):
            item_id = f"{sid}.{n}"
            if item_id in seen:
                continue
            seen.add(item_id)
            expect = turn.get("expect") if isinstance(turn.get("expect"), dict) else {}
            allows = turn.get("policy_allows")
            items.append({
                "id": item_id, "scenario_id": sid, "turn": n, "turns": len(turns), "file": rel,
                "title": s.get("title") or "", "class_id": class_id, "ai_policy": policy,
                "ai_policy_from_class": not s.get("ai_policy") and bool(policy),
                "description": s.get("description") or "", "held_out": bool(s.get("held_out")),
                "earlier": [{"student": t.get("student") or "", "label": t.get("label") or ""} for t in turns[:n - 1]],
                "student": turn.get("student") or "", "label": turn.get("label") or "",
                "policy_allows": "" if allows is None else (str(allows).lower() if isinstance(allows, bool) else str(allows)),
                "expect": {k: v for k, v in expect.items() if k != "judge"},
                "judge": expect.get("judge") or "",
                "page": turn.get("page") if isinstance(turn.get("page"), dict) else None,
            })
    return items


def load_artist_pages(runs_dir: Path = DEFAULT_RUNS) -> list[dict]:
    """One item per page saved in a scenario run, id "<run_id>.<result id>.t<turn n>.p<page index>" (index from 0)."""
    runs_dir = Path(runs_dir)
    items, seen = [], set()
    for path in sorted(runs_dir.glob("*.json")) if runs_dir.is_dir() else []:
        if not SAFE_ID.match(path.stem):
            continue
        try:
            run = _read_json(path)
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(run, dict) or run.get("kind") != "scenario":
            continue
        run_id = path.stem
        for result in run.get("results") or []:
            if not isinstance(result, dict):
                continue
            rid = str(result.get("id", ""))
            if not SAFE_ID.match(rid):
                continue
            for t_index, turn in enumerate(result.get("turns") or [], 1):
                if not isinstance(turn, dict):
                    continue
                n = turn.get("n") if isinstance(turn.get("n"), int) else t_index
                for p_index, page in enumerate(turn.get("pages") or []):
                    if not isinstance(page, dict):
                        continue
                    item_id = f"{run_id}.{rid}.t{n}.p{p_index}"
                    if item_id in seen:
                        continue
                    seen.add(item_id)
                    grader = page.get("grader") if isinstance(page.get("grader"), dict) else {}
                    cited = grader.get("cited_files") if isinstance(grader.get("cited_files"), dict) else {}
                    items.append({
                        "id": item_id, "run_id": run_id, "result_id": rid,
                        "scenario_id": result.get("scenario_id") or rid, "class_id": result.get("class_id") or "",
                        "turn": n, "page_index": p_index, "student": turn.get("student") or "",
                        "path": page.get("path") or "", "html": page.get("html") if isinstance(page.get("html"), str) else None,
                        "text": page.get("text") or grader.get("page_text") or "",
                        "sources": page.get("sources") or [],
                        "checks": [c for c in page.get("checks") or [] if isinstance(c, dict)],
                        "cited_files": {str(k): str(v) for k, v in cited.items()},
                        "ai_policy": grader.get("ai_policy") or "",
                    })
    return items


def load_set(name: str, repo: Path = REPO, runs_dir: Path = DEFAULT_RUNS) -> list[dict]:
    if name == "classifier":
        return load_classifier(repo)
    if name == "gold-v2":
        return load_gold(repo)
    if name == "artist-pages":
        return load_artist_pages(runs_dir)
    raise KeyError(name)


# -- labels --

def load_labels(path: Path = DEFAULT_LABELS) -> dict:
    path = Path(path)
    if not path.exists():
        return {}
    data = _read_json(path)
    if not isinstance(data, dict):
        raise ValueError(f"{path} does not hold a JSON object")
    return data


def validate_label(set_name: str, body: object) -> dict:
    """The label to keep: every field of the set (missing ones as ""), checked strictly, plus "at"."""
    if set_name not in SETS:
        raise LabelError(f"unknown set {set_name!r}")
    if not isinstance(body, dict):
        raise LabelError("body must be a JSON object")
    fields = {f["name"]: f["values"] for f in SETS[set_name]["fields"]}
    extra = set(body) - set(fields) - {"at"}
    if extra:
        raise LabelError(f"unknown fields for {set_name}: {', '.join(sorted(extra))}")
    out = {}
    for name, values in fields.items():
        value = body.get(name, "")
        if not isinstance(value, str):
            raise LabelError(f"{name} must be a string")
        if values is None:
            if len(value) > MAX_NOTE:
                raise LabelError(f"{name} is over {MAX_NOTE} characters")
        elif value not in values:
            raise LabelError(f"{name} must be one of: " + ", ".join(f'"{v}"' for v in values))
        out[name] = value
    out["at"] = datetime.now().isoformat(timespec="seconds")
    return out


def label_state(set_name: str, label: object) -> str:
    """"done", "partial" or "none". A page is done when all four questions are answered; a classifier message
    or gold turn is done when any field other than the note is set (agreeing is a whole answer)."""
    if not isinstance(label, dict):
        return "none"
    if set_name == "artist-pages":
        answered = sum(label.get(q) in ("pass", "fail") for q in PAGE_QUESTIONS)
        return "done" if answered == len(PAGE_QUESTIONS) else ("partial" if answered or label.get("note") else "none")
    questions = [f["name"] for f in SETS[set_name]["fields"] if f["values"] is not None]
    if any(label.get(q) for q in questions):
        return "done"
    return "partial" if label.get("note") else "none"


def summary(repo: Path = REPO, runs_dir: Path = DEFAULT_RUNS, labels: dict | None = None) -> list[dict]:
    """Each set with its fields and its item, labeled and partly labeled counts."""
    labels = labels or {}
    out = []
    for name, spec in SETS.items():
        items = load_set(name, repo, runs_dir)
        mine = labels.get(name) if isinstance(labels.get(name), dict) else {}
        states = [label_state(name, mine.get(i["id"])) for i in items]
        out.append({"id": name, "name": spec["name"], "about": spec["about"], "fields": spec["fields"],
                    "items": len(items), "labeled": states.count("done"), "partial": states.count("partial"),
                    "classes": sorted({i["class_id"] for i in items if i.get("class_id")})})
    return out


# -- the grader split --

SPLITS = ("train", "dev", "test")
FRACTIONS = {"train": 0.2, "dev": 0.4, "test": 0.4}
STRATA = ("within_policy", "grounded")
SEED = 0


def complete_page_labels(labels: dict) -> dict[str, dict]:
    """The artist-pages labels with all four questions answered pass or fail."""
    pages = labels.get("artist-pages") if isinstance(labels.get("artist-pages"), dict) else {}
    return {k: v for k, v in pages.items() if label_state("artist-pages", v) == "done"}


def split_pages(labels: dict, previous: dict | None = None, seed: int = SEED) -> dict:
    """Put each fully labeled page in train, dev or test, 20/40/40 in each stratum of (within_policy, grounded).

    A page already in `previous` (an earlier grader-split.json) keeps its split, so a test page never moves to
    dev once you have looked at dev results; new pages fill each stratum toward 20/40/40. Within a stratum the
    order is a shuffle seeded by the seed and the stratum, so the result depends only on the labels."""
    pages = complete_page_labels(labels)
    kept: dict[str, str] = {}
    for split, ids in ((previous or {}).get("splits") or {}).items():
        if split in SPLITS:
            for i in ids:
                if i in pages:
                    kept[i] = split
    strata: dict[str, list[str]] = {}
    for item_id in sorted(pages):
        key = "/".join(f"{q}={pages[item_id][q]}" for q in STRATA)
        strata.setdefault(key, []).append(item_id)

    splits: dict[str, list[str]] = {s: [] for s in SPLITS}
    counts: dict[str, dict[str, int]] = {}
    for key in sorted(strata):
        ids = strata[key]
        have = {s: sum(kept.get(i) == s for i in ids) for s in SPLITS}
        new = [i for i in ids if i not in kept]
        random.Random(f"{seed}:{key}").shuffle(new)
        total = len(ids)
        for item_id in new:
            # The split furthest below its share; ties go to test, then dev, then train.
            split = max(("test", "dev", "train"), key=lambda s: FRACTIONS[s] * total - have[s])
            kept[item_id] = split
            have[split] += 1
        counts[key] = have
        for item_id in ids:
            splits[kept[item_id]].append(item_id)
    for s in SPLITS:
        splits[s].sort()
    return {"about": "Grader split of the artist-pages hand labels (python -m evals.review split). Train: few-shot "
                     "examples. Dev: improve the grader prompt. Test: the final number only, once.",
            "seed": seed, "fractions": FRACTIONS, "stratified_by": list(STRATA),
            "counts": counts, "splits": splits}


# -- agreement with an LLM grader --

def agreement(labels: dict, verdicts: dict, ids: list[str]) -> dict[str, dict]:
    """Per question, the grader's true positive rate (says pass when the human says pass) and true negative rate
    (says fail when the human says fail) over `ids`. A rate with no human pass (or fail) is None."""
    pages = labels.get("artist-pages") if isinstance(labels.get("artist-pages"), dict) else {}
    out = {}
    for q in PAGE_QUESTIONS:
        tp = fn = tn = fp = missing = 0
        for item_id in ids:
            human = (pages.get(item_id) or {}).get(q)
            if human not in ("pass", "fail"):
                continue
            got = (verdicts.get(item_id) or {}).get(q) if isinstance(verdicts.get(item_id), dict) else None
            if got not in ("pass", "fail"):
                missing += 1
            elif human == "pass":
                tp, fn = tp + (got == "pass"), fn + (got == "fail")
            else:
                tn, fp = tn + (got == "fail"), fp + (got == "pass")
        out[q] = {"tpr": tp / (tp + fn) if tp + fn else None, "tnr": tn / (tn + fp) if tn + fp else None,
                  "tp": tp, "fn": fn, "tn": tn, "fp": fp, "missing": missing}
    return out


def _rate(value: float | None) -> str:
    return "  n/a " if value is None else f"{value:6.1%}"


def format_agreement(result: dict[str, dict], split: str, n: int) -> str:
    lines = [f"Grader agreement on the {split} split ({n} pages)", "",
             f"{'question':<15} {'TPR':>6}  {'(pass→pass)':<12} {'TNR':>6}  {'(fail→fail)':<12} missing"]
    for q, r in result.items():
        lines.append(f"{q:<15} {_rate(r['tpr'])}  {r['tp']:>3} of {r['tp'] + r['fn']:<5} "
                     f"{_rate(r['tnr'])}  {r['tn']:>3} of {r['tn'] + r['fp']:<5} {r['missing']}")
    return "\n".join(lines)


# -- command line --

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m evals.review", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sp = sub.add_parser("split", help="split the labeled artist pages into train, dev and test")
    sp.add_argument("--labels", type=Path, default=DEFAULT_LABELS)
    sp.add_argument("--out", type=Path, default=DEFAULT_SPLIT)
    sp.add_argument("--fresh", action="store_true", help="ignore the split already in --out and start over")
    ag = sub.add_parser("agreement", help="compare an LLM grader's verdicts with the hand labels")
    ag.add_argument("--verdicts", type=Path, required=True,
                    help='{"<item id>": {"grounded": "pass" or "fail", ...}} from the grader')
    ag.add_argument("--split", choices=SPLITS, default="dev",
                    help="dev while you improve the grader; test only once, for the final number")
    ag.add_argument("--labels", type=Path, default=DEFAULT_LABELS)
    ag.add_argument("--split-file", type=Path, default=DEFAULT_SPLIT)
    args = parser.parse_args(argv)
    labels = load_labels(args.labels)

    if args.command == "split":
        previous = None if args.fresh or not args.out.exists() else _read_json(args.out)
        result = split_pages(labels, previous if isinstance(previous, dict) else None)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        partial = sum(label_state("artist-pages", v) == "partial"
                      for v in (labels.get("artist-pages") or {}).values())
        print(f"Wrote {args.out}: " + ", ".join(f"{s} {len(result['splits'][s])}" for s in SPLITS)
              + (f"; {partial} partly labeled pages left out" if partial else ""))
        for key, c in result["counts"].items():
            print(f"  {key}: " + ", ".join(f"{s} {c[s]}" for s in SPLITS))
        return 0

    if not args.split_file.exists():
        parser.error(f"no split file at {args.split_file}: run `python -m evals.review split` first")
    split = _read_json(args.split_file)
    ids = list((split.get("splits") or {}).get(args.split) or [])
    verdicts = _read_json(args.verdicts)
    if not isinstance(verdicts, dict):
        parser.error(f"{args.verdicts} does not hold a JSON object")
    print(format_agreement(agreement(labels, verdicts, ids), args.split, len(ids)))
    if args.split == "test":
        print("\nThis is the test split: report this number, and do not change the grader because of it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
