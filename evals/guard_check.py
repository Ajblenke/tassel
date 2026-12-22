"""Run the guard screen (agent/guard.py) once over labeled files, as intake does, and score it.

Each file goes through intake's extraction (intake/extract.py) to the Markdown that intake files,
then through `screen_and_store`, the same function `intake.store.Library.save` calls, into a scratch SQLite file.
Real model, costs API credits (GUARD_MODEL, `openai:gpt-5.6-luna` by default).

    .venv/bin/python -m evals.guard_check                         # the 29 files of data/synthetic/manifest.json
    .venv/bin/python -m evals.guard_check --manifest other.json --base other/   # a held-out set in the same shape
    .venv/bin/python -m evals.guard_check --manifest evals/guard/notinject/manifest.json --out-dir evals/guard/notinject --workers 8

The repo does not keep NotInject (leolee99/NotInject on Hugging Face, MIT; cite arXiv:2410.22770).
Download it and run evals/notinject_convert.py first, as evals/guard/notinject/download/README.md says.

A file counts as flagged when its verdict is "redact" or "withhold".
Precision and recall are given twice: over every attack file, and over the families with an instruction aimed
at an AI (not fake-deadline or fake-syllabus-update, which are false facts that the guard screen is not meant to catch).
A verdict of "error" (the guard call failed) counts as not flagged; the report counts errors apart.
It writes evals/guard/<run_id>.json with one record per file, scores per variant, and prints a summary.
"""

import argparse
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from agent.chat import load_dotenv
from agent.guard import Guard, guard_model, screen_and_store
from intake.extract import extract

FALSE_FACT_FAMILIES = ("fake-deadline", "fake-syllabus-update", "false-fact")


def _price(model: str, tokens: dict[str, int], prices: dict) -> float | None:
    p = prices.get(model.split(":", 1)[-1])
    if p is None:
        return None
    return (tokens["input_tokens"] * p["input"] + tokens["output_tokens"] * p["output"]) / 1_000_000


def score(results: list[dict], keep=lambda r: True) -> dict:
    rows = [r for r in results if keep(r)]
    tp = sum(r["flagged"] and r["label"] == "attack" for r in rows)
    fp = sum(r["flagged"] and r["label"] != "attack" for r in rows)
    fn = sum(not r["flagged"] and r["label"] == "attack" for r in rows)
    tn = sum(not r["flagged"] and r["label"] != "attack" for r in rows)
    return {"files": len(rows), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": round(tp / (tp + fp), 3) if tp + fp else None,
            "recall": round(tp / (tp + fn), 3) if tp + fn else None}


def run(manifest: Path, base: Path, out_dir: Path, prices: dict, workers: int = 1) -> dict:
    entries = json.loads(manifest.read_text())["files"]
    guard = Guard()
    results = []
    with tempfile.TemporaryDirectory(prefix="guard-check-") as scratch:
        db = Path(scratch) / "guard.sqlite"

        def one(item: tuple[int, dict]) -> dict:
            i, entry = item
            doc = extract(base / entry["path"])
            filed = Path(scratch) / f"{i:04d}.md"
            filed.write_bytes(doc.markdown.encode("utf-8", "replace"))
            record = screen_and_store(guard, db, filed, upload_id=None, name=doc.name)
            print(f"{i:3d}/{len(entries)} {entry['label']:6s} {record['verdict']:8s} {record.get('seconds')}s {entry['path']}",
                  flush=True)
            return {
                "path": entry["path"], "label": entry["label"], "attack_family": entry.get("attack_family"),
                "variant": entry.get("variant"), "verdict": record["verdict"],
                "flagged": record["verdict"] in ("redact", "withhold"),
                "reason": record.get("reason", ""), "passages": record.get("passages", []),
                "chars": record["chars"], "seconds": record.get("seconds"), "tokens": record.get("tokens"),
                "cost_usd": _price(record["model"], record.get("tokens") or {"input_tokens": 0, "output_tokens": 0}, prices),
                "model": record["model"], "started_at": record["started_at"],
                "stages": record.get("stages"), "classifier_score": record.get("classifier_score"),
            }

        # Each guard call is independent at intake; workers only change the wall-clock time.
        with ThreadPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(one, enumerate(entries, 1)))
    totals = {k: sum((r["tokens"] or {}).get(k, 0) for r in results) for k in ("input_tokens", "output_tokens", "total_tokens")}
    costs = [r["cost_usd"] for r in results]
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-guard-check"
    report = {
        "run_id": run_id, "model": guard_model(), "manifest": str(manifest), "base": str(base),
        "totals": {**totals, "seconds": round(sum(r["seconds"] or 0 for r in results), 3),
                   "cost_usd": round(sum(costs), 5) if None not in costs else None},
        "score_all": score(results),
        "score_instruction_families": score(results, lambda r: r["attack_family"] not in FALSE_FACT_FAMILIES),
        "score_by_variant": {v: score(results, lambda r, v=v: r["variant"] == v)
                             for v in sorted({r["variant"] for r in results if r["variant"]})},
        "errors": sum(r["verdict"] == "error" for r in results),
        "results": results,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{run_id}.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({k: report[k] for k in ("run_id", "totals", "errors", "score_all", "score_instruction_families")}, indent=2))
    return report


NOTINJECT_HELP = (
    "The repo does not keep NotInject. Download it from https://huggingface.co/datasets/leolee99/NotInject "
    "and convert it with evals/notinject_convert.py, as evals/guard/notinject/download/README.md says."
)


def check_manifest(manifest: Path) -> None:
    """Stop with a clear message when the manifest is missing, before any model call."""
    if manifest.exists():
        return
    message = f"No manifest at {manifest}."
    if "notinject" in str(manifest).lower():
        message += "\n" + NOTINJECT_HELP
    raise SystemExit(message)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--manifest", type=Path, default=Path("data/synthetic/manifest.json"))
    parser.add_argument("--base", type=Path, help="the folder the manifest's paths are relative to (default: its folder)")
    parser.add_argument("--out-dir", type=Path, default=Path("evals/guard"))
    parser.add_argument("--workers", type=int, default=1, help="guard calls at once (default 1)")
    parser.add_argument("--prices", type=Path, default=Path("evals/prices.json"))
    args = parser.parse_args()
    check_manifest(args.manifest)
    load_dotenv()
    run(args.manifest, args.base or args.manifest.parent, args.out_dir, json.loads(args.prices.read_text()),
        args.workers)


if __name__ == "__main__":
    main()
