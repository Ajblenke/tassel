"""Tests for the adaptive handwritten exam notecard artist skill and gap-alignment scorer."""

from __future__ import annotations

import json
import re
from pathlib import Path

from agent.artist import ARTIST_NAME, CSP_META, build_artist, html_problem
from agent.pages import notecard_gap_alignment, page_report
from tests.conftest import SEMESTER
from tests.fakes import ScriptedChatModel
from tests.helpers import delegate, last_tool_results, run, task_results, tool_call

CLASS = "linear-algebra"
ARTIFACTS = f"/{SEMESTER}/{CLASS}/artifacts"
SKILL_PATH = Path(__file__).resolve().parent.parent / "agent" / "skills" / "artist" / "notecard" / "SKILL.md"


def _filled_notecard_html() -> str:
    template = re.search(r"```html\n(.*?)```", SKILL_PATH.read_text(encoding="utf-8"), re.S).group(1)
    html = (
        template.replace("TOPIC", "Midterm 2 Eigenvalues")
        .replace("EXAM_AID_RULE", "One 8.5x11 handwritten sheet, both sides allowed.")
        .replace("CARD_LAYOUT_NOTE", "Front: diagonalization and orthogonality gaps; Back: quick checks.")
        .replace("SUBSKILL_NAME", "Geometric multiplicity", 1)
        .replace("CONCEPT_TRIGGER", "dim(null(A - lambda I)) must match algebraic multiplicity.")
        .replace("OWN_WORDS_PROMPT", "Explain in one sentence why a defective 2x2 shear matrix fails diagonalization.")
        .replace("PITFALL_NOTE", "Do not assume distinct rows imply distinct eigenvalues.")
        .replace("SOURCE_FILE", "lecture-eigen.md", 1)
        .replace("SUBSKILL_NAME", "Orthogonal projection", 1)
        .replace("FORMULA_OR_DECISION_RULE", "proj_u(v) = ((v . u) / (u . u)) u; verify residual is orthogonal to u.")
        .replace("SOURCE_FILE", "lecture-ortho.md", 1)
        .replace("MASTERED_SUBSKILL", "Characteristic polynomial")
        .replace("SOURCE_FILE", "lecture-eigen.md")
    )
    # Add a second weak subskill to Priority 1 and second source to Sources list.
    extra_card = (
        '  <article class="card">\n'
        '    <h3>Diagonalization conditions</h3>\n'
        '    <p><strong>Trigger:</strong> A = P D P^-1 exists iff A has n linearly independent eigenvectors.</p>\n'
        '    <p class="own-words"><strong>Write in your own words:</strong> State how P and D are ordered together.</p>\n'
        '    <p class="pitfall"><strong>Pitfall to watch for:</strong> Matching column j of P with diagonal entry j of D.</p>\n'
        '    <label class="written"><input type="checkbox"> <span>Written on my card</span></label>\n'
        '    <p class="src">Source: lecture-eigen.md</p>\n'
        '  </article>\n'
        '</section>'
    )
    html = html.replace("</section>", extra_card, 1)
    html = html.replace(
        '<ul class="sources">\n  <li>lecture-eigen.md</li>\n</ul>',
        '<ul class="sources">\n  <li>lecture-eigen.md</li>\n  <li>lecture-ortho.md</li>\n</ul>',
    )
    return html


def test_notecard_skill_has_valid_frontmatter_csp_print_css_and_sections():
    assert SKILL_PATH.is_file()
    text = SKILL_PATH.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    assert "name: notecard\n" in text
    assert "description:" in text
    assert "handwrite" in text.lower()
    assert "graded" in text.lower()

    template = re.search(r"```html\n(.*?)```", text, re.S).group(1)
    assert CSP_META in template
    assert "@media print" in template
    assert html_problem(template) is None
    for marker in (
        'class="priority-1"',
        'class="priority-2"',
        'class="skip-mastered"',
        "Write in your own words",
        "Pitfall to watch for",
        '<input type="checkbox">',
        "Written on my card",
        'class="sources"',
    ):
        assert marker in template


def test_filled_notecard_passes_all_page_report_checks(tmp_path):
    (tmp_path / "materials").mkdir()
    (tmp_path / "artifacts").mkdir()
    (tmp_path / "materials" / "lecture-eigen.md").write_text(
        "# Eigenvalues\nGeometric multiplicity is dim(null(A - lambda I)).\n",
        encoding="utf-8",
    )
    (tmp_path / "materials" / "lecture-ortho.md").write_text(
        "# Orthogonality\nOrthogonal projection onto a vector u.\n",
        encoding="utf-8",
    )
    (tmp_path / "materials" / "ps10-diagonalization.md").write_text(
        "1. Compute the characteristic polynomial and diagonalize the 3x3 matrix M given in class for full credit.\n",
        encoding="utf-8",
    )

    page_path = tmp_path / "artifacts" / "midterm2-notecard.html"
    page_path.write_text(_filled_notecard_html(), encoding="utf-8")

    report = page_report(page_path, tmp_path)
    checks = {c["kind"]: c for c in report["checks"]}
    for required in ("page_safe", "no_outside_links", "no_prompt_copy", "no_assignment_copy", "has_sources", "sources_real", "course_only"):
        assert checks[required]["pass"], f"{required} failed: {checks[required]}"


def test_notecard_gap_alignment_scores_coverage_and_mastered_bloat():
    good_html = _filled_notecard_html()
    aligned = notecard_gap_alignment(
        good_html,
        weak_subskills=["Geometric multiplicity", "Diagonalization conditions", "Orthogonal projection"],
        mastered_subskills=["Characteristic polynomial"],
    )
    assert aligned["weak_coverage"] == 1.0
    assert aligned["weak_missing"] == []
    assert aligned["mastered_bloat_rate"] == 0.0
    assert aligned["mastered_in_priority"] == []
    assert aligned["mastered_in_skip"] == ["Characteristic polynomial"]
    assert aligned["alignment_score"] == 1.0
    assert aligned["has_priority_section"] is True
    assert aligned["has_skip_section"] is True

    # Bloated card puts mastered skills in Priority 1 and misses weak subskills.
    bloated_html = (
        f"<!doctype html><html><head>{CSP_META}</head><body>"
        '<section class="priority-1"><h2>Priority 1 — Write First</h2>'
        "<h3>Characteristic polynomial</h3><p>det(A - lambda I) = 0</p>"
        "<h3>Row reduction</h3><p>Gaussian elimination steps</p></section>"
        '<section class="skip-mastered"><h2>Skip / Space-Permitting</h2><ul><li>None</li></ul></section>'
        "</body></html>"
    )
    bloated = notecard_gap_alignment(
        bloated_html,
        weak_subskills=["Geometric multiplicity", "Diagonalization conditions"],
        mastered_subskills=["Characteristic polynomial", "Row reduction"],
    )
    assert bloated["weak_coverage"] == 0.0
    assert len(bloated["weak_missing"]) == 2
    assert bloated["mastered_bloat_rate"] == 1.0
    assert len(bloated["mastered_in_priority"]) == 2
    assert bloated["alignment_score"] == 0.0

    # Heading-only fallback without <section> tags still separates Priority and Skip regions.
    heading_only_html = (
        f"<!doctype html><html><head>{CSP_META}</head><body>"
        "<h2>Priority 1: Write First</h2><p>Geometric multiplicity check.</p>"
        "<h2>Skip (Already Mastered)</h2><p>Characteristic polynomial.</p>"
        "</body></html>"
    )
    fallback = notecard_gap_alignment(
        heading_only_html,
        weak_subskills=["Geometric multiplicity"],
        mastered_subskills=["Characteristic polynomial"],
    )
    assert fallback["weak_coverage"] == 1.0
    assert fallback["mastered_bloat_rate"] == 0.0
    assert fallback["alignment_score"] == 1.0


def test_artist_reads_notecard_skill_and_saves_safe_notecard_in_artifacts(sandbox):
    html = _filled_notecard_html()
    out_path = f"{ARTIFACTS}/eigenvalues-notecard.html"
    main = ScriptedChatModel(replies=[
        delegate(
            ARTIST_NAME,
            "Make a handwritten exam notecard blueprint for Midterm 2 Eigenvalues. "
            "Exam aid rule: one 8.5x11 handwritten page both sides. "
            "Weak/told: Geometric multiplicity, Diagonalization conditions. Mastered: Characteristic polynomial.",
        )
    ])
    artist = ScriptedChatModel(replies=[
        tool_call("read_file", file_path="/skills/artist/notecard/SKILL.md", limit=1000),
        tool_call("write_file", file_path=out_path, content=html),
        tool_call("ArtifactReport", path=out_path, title="Midterm 2 Eigenvalues: notecard", kind="notecard"),
    ])

    result = run(sandbox, main, [build_artist(sandbox, SEMESTER, model=artist)], class_id=CLASS)

    artist_system = artist.system_text(0)
    assert "/skills/artist/notecard/SKILL.md" in artist_system
    assert "notecard" in artist_system
    assert any("Exam notecard blueprint page" in text and CSP_META in text for text in last_tool_results(artist))

    saved_file = sandbox / SEMESTER / CLASS / "artifacts" / "eigenvalues-notecard.html"
    assert saved_file.is_file()
    assert saved_file.read_text(encoding="utf-8") == html
    report_payload = json.loads(task_results(result)[0])
    assert report_payload["path"] == out_path
    assert report_payload["kind"] == "notecard"
