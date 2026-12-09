"""Build the static site for GitHub Pages: the write-up, its assets, the docs pages, and the paper.

    uv run python scripts/build_site.py [--out _site] [--paper paper/main.pdf]

_site/index.html     the write-up, with its demo links sent to the README's install steps,
                     because the demo needs the local server and the student's own key
_site/static/        the files the write-up and the docs pages use
_site/docs/          one page per reader-facing doc, and index.html (webapp/docsite.py)
_site/paper.pdf      copied from --paper when that file exists
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from webapp.docsite import build_docs  # noqa: E402

STATIC = REPO / "webapp" / "static"
INSTALL = "https://github.com/Ajblenke/tassel/blob/main/README.md#install-and-try-it"
# Files the docs pages use, on top of what the write-up names.
DOCS_ASSETS = ["writeup.css", "docs.css", "favicon.svg"]


def online_writeup(text: str) -> str:
    """The write-up with each demo link pointing at the install steps, and the button text saying so."""
    text = text.replace('href="demo">Try it <span', f'href="{INSTALL}">Install it <span')
    text = text.replace('href="demo">Open the demo<', f'href="{INSTALL}">Install it on your computer<')
    text = text.replace('href="demo"', f'href="{INSTALL}"')
    if 'href="demo"' in text:
        raise SystemExit("a demo link was not replaced")
    if re.search(r">Try it <span|>Open the demo<", text):
        raise SystemExit("a demo button kept its text")
    return text


def static_files(writeup: str) -> list[str]:
    """The files under static/ the write-up names, and the docs pages' own; fonts are copied as a folder."""
    named = set(re.findall(r"""static/([A-Za-z0-9_.-]+\.[a-z0-9]+)""", writeup))
    return sorted(named | set(DOCS_ASSETS))


def inline_doodles(writeup: str) -> str:
    """Keep SVG symbols visible in offline file previews, which block external use references."""
    sprite = (STATIC / "writeup-doodles.svg").read_text(encoding="utf-8")
    _, symbols = sprite.split("\n", 1)
    sprite = '<svg width="0" height="0" aria-hidden="true" focusable="false" hidden>\n' + symbols
    writeup = writeup.replace('href="static/writeup-doodles.svg#', 'href="#')
    return writeup.replace('<body class="writeup">', '<body class="writeup">\n' + sprite, 1)


def build(out: Path, paper: Path | None) -> list[Path]:
    if out.exists():
        shutil.rmtree(out)
    (out / "static").mkdir(parents=True)
    writeup = (STATIC / "writeup.html").read_text(encoding="utf-8")
    (out / "index.html").write_text(inline_doodles(online_writeup(writeup)), encoding="utf-8")
    for name in static_files(writeup):
        source = STATIC / name
        if not source.is_file():
            raise SystemExit(f"the write-up names static/{name}, which is missing")
        shutil.copy2(source, out / "static" / name)
    shutil.copytree(STATIC / "fonts", out / "static" / "fonts", ignore=shutil.ignore_patterns("*.md"))
    if (STATIC / "vendor").is_dir():
        shutil.copytree(STATIC / "vendor", out / "static" / "vendor", ignore=shutil.ignore_patterns("*.md", "SHA256SUMS"))
    written = build_docs(out / "docs")
    if paper and paper.is_file():
        shutil.copy2(paper, out / "paper.pdf")
    return written


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=REPO / "_site")
    parser.add_argument("--paper", type=Path, default=REPO / "paper" / "main.pdf",
                        help="the report PDF, copied to paper.pdf when it exists (default: paper/main.pdf)")
    args = parser.parse_args(argv)
    pages = build(args.out, args.paper)
    print(f"built {args.out}: write-up, {len(pages)} docs pages"
          + (", paper.pdf" if (args.out / "paper.pdf").exists() else ", no paper.pdf"))


if __name__ == "__main__":
    main()
