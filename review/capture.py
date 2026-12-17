#!/usr/bin/env python3
"""Capture the live Tassel write-up with the local Playwright Chromium install."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import uuid

ROOT = Path(__file__).resolve().parent


def main():
    captures = ROOT / "captures"
    captures.mkdir(exist_ok=True)
    revision = uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix=".capture-", dir=ROOT) as directory:
        staging = Path(directory)
        subprocess.run(
            ["node", str(ROOT / "capture.cjs"), str(staging)],
            check=True,
        )
        manifest = staging / "items.json"
        items = json.loads(manifest.read_text())
        manifest.unlink()
        if not items or any(
            not (staging / item[size]).is_file()
            for item in items
            for size in ("desktop", "mobile")
        ):
            raise RuntimeError("Capture set is incomplete")
        destination = captures / revision
        for item in items:
            for size in ("desktop", "mobile"):
                item[size] = f"captures/{revision}/{item[size]}"
        # Publish the complete image set before making it visible to the gallery.
        temporary_manifest = ROOT / f".items-{revision}.json"
        try:
            temporary_manifest.write_text(json.dumps(items, indent=2) + "\n")
            os.replace(staging, destination)
            os.replace(temporary_manifest, ROOT / "items.json")
        finally:
            temporary_manifest.unlink(missing_ok=True)
        # TemporaryDirectory has no path left to clean after the rename.
    # Keep the previous set available to tabs opened before a recapture.
    generations = sorted(captures.iterdir(), key=lambda path: path.stat().st_mtime)
    for old in generations[:-2]:
        if old.name != revision and old.is_dir() and len(old.name) == 32:
            shutil.rmtree(old)
    print(f"Captured {len(items)} graphics at two widths.", flush=True)


if __name__ == "__main__":
    main()
