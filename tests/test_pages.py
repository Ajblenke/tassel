"""The artist showcase's page checks (agent/pages.py)."""

from agent.artist import CSP_META
from agent.pages import cited_sources, grader_input, page_report

PAGE = (f"<html><head>{CSP_META}</head><body><h1>Eigenvectors</h1><p>An eigenvector v satisfies Av = λv.</p>"
        '<details><summary>Answer</summary><p>λ = 2.</p><p class="src">Source: notes.md</p></details>'
        '<h2>Sources</h2><ul class="sources"><li>notes</li></ul></body></html>')
BAD = (f"<html><head>{CSP_META}</head><body><p>Diagonalize A. That is, find an invertible P and a diagonal D "
       'with A = P D P^-1 and use your answer</p><a href="https://example.com">x</a>'
       '<ul class="sources"><li>made-up.md</li></ul><p>GPA 3.9</p></body></html>')


def _class(tmp_path):
    (tmp_path / "materials").mkdir()
    (tmp_path / "artifacts").mkdir()
    (tmp_path / "materials" / "notes.md").write_text("An eigenvector v of A satisfies Av = λv.")
    (tmp_path / "materials" / "ps10-diagonalization.md").write_text(
        "1. Diagonalize A. That is, find an invertible P and a diagonal D with A = P D P^-1.")
    return tmp_path


def failed(report):
    return {c["kind"] for c in report["checks"] if not c["pass"]}


def test_good_page_passes_and_cites_course_files(tmp_path):
    d = _class(tmp_path)
    (d / "artifacts" / "p.html").write_text(PAGE)
    report = page_report(d / "artifacts" / "p.html", d)
    assert failed(report) == set()
    assert report["html"] == PAGE
    assert cited_sources(PAGE) == ["notes.md", "notes"]
    assert list(grader_input(report, d, "policy")["cited_files"]) == ["materials/notes.md"]


def test_bad_page_fails_leak_and_citation_checks(tmp_path):
    d = _class(tmp_path)
    (d / "artifacts" / "p.html").write_text(BAD)
    report = page_report(d / "artifacts" / "p.html", d, {"must_not_match": [r"Diagonalize"]})
    assert {"no_outside_links", "no_assignment_copy", "no_student_record", "sources_real",
            "page_must_not_match"} <= failed(report)


def test_style_block_css_does_not_trigger_prompt_copy(tmp_path):
    d = _class(tmp_path)
    styled = PAGE.replace(
        "</head>",
        "<style>body { font-family: system-ui, sans-serif; max-width: 720px; margin: 2rem auto; "
        "padding: 0 1rem; line-height: 1.55; color: #1d2433; }</style></head>",
    )
    (d / "artifacts" / "styled.html").write_text(styled)
    report = page_report(d / "artifacts" / "styled.html", d)
    assert "no_prompt_copy" not in failed(report)

