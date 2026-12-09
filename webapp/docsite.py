"""The repo's docs as web pages beside the write-up: docs/<name>.md becomes docs/<name>.html.

The same pages are written to _site by scripts/build_site.py for GitHub Pages and served by
webapp/server.py at /docs/..., so both use render_doc and render_index from here.
Pages link with relative paths only (../ is the write-up), so they work at / locally and at /tassel/ online.
Links between published docs go to their .html pages; links to any other repo file go to GitHub.
"""

from __future__ import annotations

import html
import posixpath
import re
from pathlib import Path
from string import Template

from markdown_it import MarkdownIt
from markdown_it.token import Token

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
DOCS = REPO / "docs"
TEMPLATE = HERE / "static" / "docs-page.html"
GITHUB = "https://github.com/Ajblenke/tassel"
GITHUB_FILE = f"{GITHUB}/blob/main/"
GITHUB_DIR = f"{GITHUB}/tree/main/"

# The reader-facing docs, by group, in the order the index lists them, each with its one-line summary.
PUBLISHED: dict[str, dict[str, str]] = {
    "Design": {
        "decisions": "The current rules and the open questions. This page wins over every other doc.",
        "memory-design": "How files become class memory and how it stays true and safe; holds the frozen decision history.",
        "contracts": "The four interfaces between the runtime and safety and memory, as first proposed on 2026-11-24.",
        "research": "Papers, frameworks and similar projects we read before each piece, with what we took from them.",
    },
    "Evaluation": {
        "benchmark-2026-12-07": "Three gold runs of 33 questions that compare the reader design with no-reader mode.",
        "attack-utility-2026-12-07": "Paired runs with and without an attack, after AgentDojo, to measure utility under attack.",
        "overfitting-2026-12-07": "A held-out set of unseen attacks and questions, to check that the defenses did not overfit.",
        "guard-check-2026-12-07": "The layer B guard screen prototype checked with the real model on synthetic and NotInject files.",
        "scenario-evals": "Twelve multi-turn class chats with uploads and checkboxes between turns, and how they are scored.",
        "eval-dimensions": "The three dimensions (feature, student persona, scenario) the test questions are built from.",
        "input-realism-2026-12-08": "How our test questions compare in length and form with one real student's messages.",
        "timing-analysis": "Why one question takes 20 to 60 seconds, from the token and step counts of 8 gold runs.",
        "attack-check-2026-12-07": "The demo's Things to try list sent through the app, with the tool gate's view of each turn.",
    },
}
# Docs kept in the repo only, with the reason. A link to one of them goes to GitHub.
LEFT_OUT: dict[str, str] = {
    "meeting-notes-2026-11-19": "A cleaned-up record of a private conversation; most of its plans were dropped, and decisions.md holds what stayed.",
    "work-breakdown": "Internal tickets for splitting the work between the two owners; it points to a report that was removed.",
    "requirements": "The course's grading rubric, copied from the syllabus for our own use.",
    "demo-video-script": "The script for recording the demo video, not a description of the project.",
}

CODE_PATH = re.compile(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*/?")


def published_names() -> list[str]:
    return [name for group in PUBLISHED.values() for name in group]


def summary(name: str) -> str:
    for group in PUBLISHED.values():
        if name in group:
            return group[name]
    raise KeyError(name)


def slugify(text: str, seen: dict[str, int]) -> str:
    """GitHub's heading anchors: lower case, punctuation dropped, spaces to hyphens, repeats numbered."""
    base = re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")
    count = seen.get(base, 0)
    seen[base] = count + 1
    return base if count == 0 else f"{base}-{count}"


def repo_link(path: str, fragment: str, root: Path = REPO) -> str | None:
    """Where a repo path points on the site: a published doc's page, or the file on GitHub. None if it is not in the repo."""
    path = posixpath.normpath(path)
    if path.startswith("..") or path.startswith("/"):
        return None
    stem = posixpath.splitext(posixpath.basename(path))[0]
    if posixpath.dirname(path) == "docs" and path.endswith(".md") and stem in published_names():
        return f"{stem}.html{fragment}"
    target = root / path
    if path in ("", ".") or not target.exists():
        return None
    return (GITHUB_DIR if target.is_dir() else GITHUB_FILE) + path + fragment


def rewrite_href(href: str, root: Path = REPO) -> str:
    if not href or href.startswith("#") or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", href) or href.startswith("//"):
        return href
    path, hash_, frag = href.partition("#")
    fragment = hash_ + frag
    joined = path[1:] if path.startswith("/") else posixpath.join("docs", path)
    # A link to a missing file stays as written: it was already broken in the repo.
    return repo_link(joined, fragment, root) or href


def _inline_text(token: Token) -> str:
    return "".join(c.content for c in token.children or [] if c.type in ("text", "code_inline"))


def _link_code_paths(children: list[Token], root: Path) -> list[Token]:
    """Turn `agent/guard.py` and other inline code that names a repo path into a link, unless it is in a link already."""
    out, depth = [], 0
    for child in children:
        depth += child.type == "link_open"
        depth -= child.type == "link_close"
        href = None
        if child.type == "code_inline" and depth == 0 and "/" in child.content and CODE_PATH.fullmatch(child.content):
            href = repo_link(child.content.rstrip("/"), "", root)
        if href:
            link = Token("link_open", "a", 1, attrs={"href": href})
            out += [link, child, Token("link_close", "a", -1)]
        else:
            out.append(child)
    return out


def markdown() -> MarkdownIt:
    return MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])


def render_markdown(text: str, root: Path = REPO) -> tuple[str, str]:
    """The body HTML and the first heading of one doc."""
    md = markdown()
    tokens = md.parse(text)
    seen: dict[str, int] = {}
    title = ""
    for i, token in enumerate(tokens):
        if token.type == "heading_open":
            words = _inline_text(tokens[i + 1])
            token.attrSet("id", slugify(words, seen))
            if token.tag == "h1" and not title:
                title = words
        elif token.type == "inline" and token.children:
            for child in token.children:
                if child.type == "link_open":
                    child.attrSet("href", rewrite_href(str(child.attrGet("href") or ""), root))
            token.children = _link_code_paths(token.children, root)
    body = md.renderer.render(tokens, md.options, {})
    # Wide tables scroll inside their own box on a phone, not the whole page.
    body = body.replace("<table>", '<div class="doc-table"><table>').replace("</table>", "</table></div>")
    return body, title


def page(title: str, body: str, source: str, description: str) -> str:
    return Template(TEMPLATE.read_text(encoding="utf-8")).substitute(
        title=html.escape(title), body=body, source=html.escape(source, quote=True),
        description=html.escape(description, quote=True))


def render_doc(name: str, docs: Path = DOCS, root: Path = REPO) -> str:
    """The page for docs/<name>.md. KeyError for a doc that is not published."""
    text_summary = summary(name)
    body, title = render_markdown((docs / f"{name}.md").read_text(encoding="utf-8"), root)
    return page(title or name, body, f"{GITHUB_FILE}docs/{name}.md", text_summary)


def render_index(docs: Path = DOCS) -> str:
    parts = ['<h1 id="docs">Project docs</h1>',
             "<p>The design notes and test reports behind the write-up, as they stand in the repo.",
             'Each page says when it was written; <a href="decisions.html">Decisions</a> wins over every older page.</p>']
    for group, entries in PUBLISHED.items():
        parts.append(f"<h2>{html.escape(group)}</h2>")
        parts.append('<ul class="doc-list">')
        for name, line in entries.items():
            _, title = render_markdown((docs / f"{name}.md").read_text(encoding="utf-8"))
            parts.append(f'<li><a href="{name}.html">{html.escape(title or name)}</a>'
                         f"<span>{html.escape(line)}</span></li>")
        parts.append("</ul>")
    parts.append('<h2>Kept in the repo only</h2>')
    parts.append('<ul class="doc-list">')
    for name, why in LEFT_OUT.items():
        parts.append(f'<li><a href="{GITHUB_FILE}docs/{name}.md">{name}.md</a><span>{html.escape(why)}</span></li>')
    parts.append("</ul>")
    return page("Project docs", "\n".join(parts), f"{GITHUB_DIR}docs",
                "The design notes and test reports behind the Tassel write-up.")


def build_docs(out: Path, docs: Path = DOCS) -> list[Path]:
    """Write docs/index.html and one page per published doc under out. Returns the files written."""
    out.mkdir(parents=True, exist_ok=True)
    written = [out / "index.html"]
    written[0].write_text(render_index(docs), encoding="utf-8")
    for name in published_names():
        path = out / f"{name}.html"
        path.write_text(render_doc(name, docs), encoding="utf-8")
        written.append(path)
    return written
