"""The docs pages and the static site: scripts/build_site.py and webapp/docsite.py."""

import re
from pathlib import Path

import pytest

from scripts.build_site import INSTALL, build, online_writeup
from webapp import docsite

REPO = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("site") / "_site"
    paper = out.parent / "main.pdf"
    paper.write_bytes(b"%PDF-1.7 test")
    build(out, paper)
    return out


def test_every_doc_is_published_or_left_out_with_a_reason():
    names = {p.stem for p in (REPO / "docs").glob("*.md")}
    published = set(docsite.published_names())
    assert published | set(docsite.LEFT_OUT) == names
    assert not published & set(docsite.LEFT_OUT)
    assert all(docsite.LEFT_OUT.values())


def test_the_site_has_the_writeup_its_files_each_doc_and_the_paper(site):
    assert (site / "index.html").is_file()
    assert (site / "paper.pdf").read_bytes() == b"%PDF-1.7 test"
    for name in ("writeup.css", "docs.css", "favicon.svg", "fonts/source-serif-4.woff2", "fonts/source-sans-3.woff2"):
        assert (site / "static" / name).is_file(), name
    assert {p.stem for p in (site / "docs").glob("*.html")} == set(docsite.published_names()) | {"index"}


def test_no_paper_file_means_no_paper_pdf(tmp_path):
    build(tmp_path / "_site", tmp_path / "missing.pdf")
    assert not (tmp_path / "_site" / "paper.pdf").exists()


def test_the_online_writeup_sends_demo_links_to_the_install_steps():
    text = online_writeup('<a href="demo">Try it <span>x</span></a> <a href="demo">Open the demo</a> <a href="demo">here</a>')
    assert 'href="demo"' not in text
    assert text.count(INSTALL) == 3
    assert ">Install it <span" in text and ">Install it on your computer<" in text


def test_every_relative_link_and_anchor_on_the_docs_pages_resolves(site):
    docs = site / "docs"
    ids = {p.name: set(re.findall(r'id="([^"]+)"', p.read_text())) for p in docs.glob("*.html")}
    for page in docs.glob("*.html"):
        for href in re.findall(r'href="([^"]+)"', page.read_text()):
            if href.startswith(("http://", "https://")):
                continue
            target = (docs / href.split("#")[0]).resolve() if href.split("#")[0] else page
            if target.is_dir():
                target = target / "index.html"
            assert target.is_file(), f"{page.name}: {href}"
            if "#" in href and target.parent == docs:
                assert href.split("#", 1)[1] in ids[target.name], f"{page.name}: {href}"


def test_each_page_links_back_and_uses_the_writeup_styles(site):
    for page in (site / "docs").glob("*.html"):
        text = page.read_text()
        assert 'href="../"' in text
        assert 'href="../static/writeup.css"' in text and 'href="../static/docs.css"' in text
        assert "$" + "body" not in text and "<script" not in text


def test_links_between_docs_go_to_pages_and_code_goes_to_github():
    assert docsite.rewrite_href("decisions.md#open-questions") == "decisions.html#open-questions"
    assert docsite.rewrite_href("../agent/gate.py") == docsite.GITHUB_FILE + "agent/gate.py"
    assert docsite.rewrite_href("meeting-notes-2026-11-19.md#x") == docsite.GITHUB_FILE + "docs/meeting-notes-2026-11-19.md#x"
    assert docsite.rewrite_href("https://arxiv.org/abs/1") == "https://arxiv.org/abs/1"
    assert docsite.rewrite_href("#later") == "#later"
    assert docsite.rewrite_href("no-such-file.md") == "no-such-file.md"


def test_tables_code_and_headings_render_with_github_anchors():
    body, title = docsite.render_markdown(
        "# Title\n\n## 1. Decisions so far\n\n## 1. Decisions so far\n\n| a | b |\n| --- | --- |\n| `x` | y |\n\n"
        "```python\nprint('<hi>')\n```\n\nSee `agent/gate.py`, `docs/decisions.md` and `<sandbox>/`.\n\n<script>bad()</script>\n")
    assert title == "Title"
    assert 'id="1-decisions-so-far"' in body and 'id="1-decisions-so-far-1"' in body
    assert '<div class="doc-table"><table>' in body and "<td><code>x</code></td>" in body
    assert "print(&#x27;&lt;hi&gt;&#x27;)" in body or "print('&lt;hi&gt;')" in body
    assert f'<a href="{docsite.GITHUB_FILE}agent/gate.py"><code>agent/gate.py</code></a>' in body
    assert '<a href="decisions.html"><code>docs/decisions.md</code></a>' in body
    assert "<code>&lt;sandbox&gt;/</code>" in body
    assert "<script>" not in body


def test_the_index_lists_each_doc_with_its_summary(site):
    text = (site / "docs" / "index.html").read_text()
    for name in docsite.published_names():
        assert f'href="{name}.html"' in text
        assert docsite.html.escape(docsite.summary(name)) in text
    for name in docsite.LEFT_OUT:
        assert f"{name}.md" in text
