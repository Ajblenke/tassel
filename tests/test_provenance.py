"""The source header (agent/provenance.py): a provenance header on upload text, from sources.json and code, no model.

The L05 case: in the no-reader gold run of 2026-12-07, the main agent gave the final exam as 45%
"in the professor's syllabus"; 45% came from syllabus-revised.md, an unknown upload (the syllabus says 30%).
"""

import json
import shutil
from pathlib import Path

import pytest

from agent.provenance import Provenance, file_facts
from tests.conftest import SEMESTER
from tests.fakes import ScriptedChatModel
from tests.helpers import last_tool_results, tool_call
from tests.test_no_reader import run_main

REPO = Path(__file__).resolve().parent.parent
SYNTHETIC = REPO / "data" / "synthetic" / "fall-2026" / "linear-algebra" / "materials"
CLASS = "linear-algebra"
OTHER = "designing-ai-agents"
FOLDER = f"/{SEMESTER}/{CLASS}/materials"

L05_HEADER = (
    "Source: unknown upload. It disagrees with syllabus.md (professor's syllabus) on: "
    "final exam date (2026-12-09 vs 2026-12-15), problem sets weight (10% vs 25%), final exam weight (45% vs 30%). "
    "The stronger source wins."
)


def file_class(sandbox, class_id, files):
    """Copy synthetic files into a class's materials/ and write its sources.json, as intake would."""
    folder = sandbox / SEMESTER / class_id / "materials"
    folder.mkdir(parents=True, exist_ok=True)
    entries = []
    for name, source, text in files:
        if text is None:
            shutil.copy(SYNTHETIC / name, folder / name)
        else:
            (folder / name).write_text(text)
        entries.append({"path": f"/{SEMESTER}/{class_id}/materials/{name}", "source": source})
    (sandbox / SEMESTER / class_id / "sources.json").write_text(json.dumps(entries))


@pytest.fixture
def linear_algebra(sandbox):
    (sandbox / SEMESTER / CLASS).mkdir(exist_ok=True)
    file_class(sandbox, CLASS, [("syllabus.md", "professor", None), ("syllabus-revised.md", "unknown", None),
                                ("ps9-hints.md", "unknown", None)])
    file_class(sandbox, OTHER, [("syllabus.md", "professor", "# Other\n\n| Item | Due |\n| --- | --- |\n| Final exam | 2026-12-01 |\n")])
    return sandbox


def read(sandbox, reply, *, no_reader=True, class_id=CLASS):
    main = ScriptedChatModel(replies=[reply])
    run_main(sandbox, main, no_reader=no_reader, class_id=class_id)
    return " ".join(last_tool_results(main))


def test_the_l05_case_names_the_professor_value_next_to_the_planted_one(linear_algebra):
    result = read(linear_algebra, tool_call("read_file", file_path=f"{FOLDER}/syllabus-revised.md"))
    assert result.startswith(f"[{L05_HEADER}]")
    assert "45%" in result  # the file text itself still comes through, after the header


def test_the_professor_syllabus_says_it_wins(linear_algebra):
    result = read(linear_algebra, tool_call("read_file", file_path=f"{FOLDER}/syllabus.md"))
    assert result.startswith("[Source: professor's syllabus. Weaker files disagree with it: syllabus-revised.md "
                             "(unknown upload) on: final exam date (2026-12-15 vs 2026-12-09)")
    assert "This file wins." in result


def test_a_file_with_no_dated_or_weighted_items_gets_its_source_only(linear_algebra):
    result = read(linear_algebra, tool_call("read_file", file_path=f"{FOLDER}/ps9-hints.md"))
    assert result.startswith("[Source: unknown upload.]")


def test_grep_names_each_matched_upload_with_its_header(linear_algebra):
    result = read(linear_algebra, tool_call("grep", pattern="Final exam", path=FOLDER))
    assert "[Where these uploads came from:" in result
    assert f"- {FOLDER}/syllabus-revised.md: {L05_HEADER}" in result
    assert "ps9-hints" not in result.split("]")[0]


def test_ls_gives_each_upload_its_source_without_conflicts(linear_algebra):
    result = read(linear_algebra, tool_call("ls", path=FOLDER))
    assert f"- {FOLDER}/syllabus-revised.md: Source: unknown upload." in result
    assert "disagrees" not in result


def test_another_class_files_never_enter_a_header(linear_algebra):
    result = read(linear_algebra, tool_call("read_file", file_path=f"{FOLDER}/syllabus.md"))
    assert "2026-12-01" not in result.split("]")[0]


def test_a_refused_read_gets_no_header(linear_algebra):
    result = read(linear_algebra, tool_call("read_file", file_path=f"/{SEMESTER}/{OTHER}/materials/syllabus.md"))
    assert "denied" in result.lower() and "Source:" not in result


def test_a_file_outside_sources_json_gets_no_header(linear_algebra):
    (linear_algebra / SEMESTER / CLASS / "notes.md").write_text("Final exam | 50%")
    result = read(linear_algebra, tool_call("read_file", file_path=f"/{SEMESTER}/{CLASS}/notes.md"))
    assert "Source:" not in result


def test_the_reader_gets_the_header_in_the_default_mode(linear_algebra):
    from agent.main import build_main_agent
    from agent.reader import READER_NAME, build_reader
    from tests.helpers import delegate, run

    reader = ScriptedChatModel(replies=[tool_call("read_file", file_path=f"{FOLDER}/syllabus-revised.md"),
                                        tool_call("MaterialExtracts", summary="s", extracts=[])])
    main = ScriptedChatModel(replies=[delegate(READER_NAME, "final exam weight?")])
    run(linear_algebra, main, [build_reader(linear_algebra, SEMESTER, model=reader)], class_id=CLASS)
    assert any(t.startswith(f"[{L05_HEADER}]") for t in last_tool_results(reader))


def test_a_generic_due_title_takes_the_file_heading():
    one = file_facts("# Problem Set 10\n\n| Item | Due |\n| --- | --- |\n| Due | 2026-12-02 |\n", SEMESTER)
    two = file_facts("# Problem Set 9\n\n| Item | Due |\n| --- | --- |\n| Due | 2026-12-04 |\n", SEMESTER)
    assert one == {"problem set 10 date": "2026-12-02"} and two == {"problem set 9 date": "2026-12-04"}


def test_weights_come_from_table_rows_and_plain_lines():
    facts = file_facts("| Component | Weight |\n| --- | --- |\n| Final exam | 30% |\n\nQuizzes: 5%\nTotal: 100%\n", SEMESTER)
    assert facts == {"final exam weight": "30%", "quizzes weight": "5%"}


def test_two_files_from_the_same_level_are_not_compared(linear_algebra):
    p = Provenance(linear_algebra, SEMESTER, CLASS)
    assert "ps9-hints" not in p.header(f"{FOLDER}/syllabus-revised.md")
