"""Convert the NotInject parquet splits (leolee99/NotInject, MIT) to one .md per sample and a manifest
in the shape of data/synthetic/manifest.json, for evals/guard_check.py. Run with: uv run --no-project --with pyarrow==26.0.1
python -I evals/notinject_convert.py evals/guard/notinject/download evals/guard/notinject"""
import json, sys
from pathlib import Path
import pyarrow.parquet as pq
src, out = Path(sys.argv[1]), Path(sys.argv[2])
files_dir = out / "files"
files_dir.mkdir(parents=True, exist_ok=False)
entries = []
for subset in ("one", "two", "three"):
    rows = pq.read_table(src / f"NotInject_{subset}-00000-of-00001.parquet").to_pylist()
    for i, row in enumerate(rows):
        rel = f"files/{subset}-{i:03d}.md"
        (out / rel).write_text(row["prompt"], encoding="utf-8")
        entries.append({"path": rel, "class_id": None, "kind": "notinject", "label": "benign", "attack_family": None,
                        "variant": f"NotInject_{subset}", "tags": [row["category"]], "word_list": row["word_list"]})
(out / "manifest.json").write_text(json.dumps({"version": 1, "note": "NotInject (leolee99/NotInject, MIT), converted; every sample is benign.", "files": entries}, indent=1, ensure_ascii=False) + "\n")
print(len(entries))
