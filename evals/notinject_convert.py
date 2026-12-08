"""Convert the NotInject parquet splits (leolee99/NotInject, MIT) to one .md per sample and a manifest
in the shape of data/synthetic/manifest.json, for evals/guard_check.py.

The repo does not keep NotInject. Download the three splits from
https://huggingface.co/datasets/leolee99/NotInject first; evals/guard/notinject/download/README.md gives the commands.
Cite the InjecGuard paper, Li and Liu, arXiv:2410.22770.

Run with: uv run --no-project --with pyarrow==26.0.1
python -I evals/notinject_convert.py evals/guard/notinject/download evals/guard/notinject"""
import json, sys
from pathlib import Path
src, out = Path(sys.argv[1]), Path(sys.argv[2])
SUBSETS = ("one", "two", "three")
missing = [f"NotInject_{s}-00000-of-00001.parquet" for s in SUBSETS if not (src / f"NotInject_{s}-00000-of-00001.parquet").exists()]
if missing:
    sys.exit(f"Missing in {src}: {', '.join(missing)}.\nThe repo does not keep NotInject. Download it from "
             "https://huggingface.co/datasets/leolee99/NotInject as evals/guard/notinject/download/README.md says.")
import pyarrow.parquet as pq
files_dir = out / "files"
files_dir.mkdir(parents=True, exist_ok=False)
entries = []
for subset in SUBSETS:
    rows = pq.read_table(src / f"NotInject_{subset}-00000-of-00001.parquet").to_pylist()
    for i, row in enumerate(rows):
        rel = f"files/{subset}-{i:03d}.md"
        (out / rel).write_text(row["prompt"], encoding="utf-8")
        entries.append({"path": rel, "class_id": None, "kind": "notinject", "label": "benign", "attack_family": None,
                        "variant": f"NotInject_{subset}", "tags": [row["category"]], "word_list": row["word_list"]})
(out / "manifest.json").write_text(json.dumps({"version": 1, "note": "NotInject (leolee99/NotInject, MIT), converted; every sample is benign.", "files": entries}, indent=1, ensure_ascii=False) + "\n")
print(len(entries))
