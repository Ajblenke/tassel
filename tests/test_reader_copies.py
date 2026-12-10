"""The reader may not pass uploads to the main agent word for word (D23).

In the first real-model run (issue #13), the main agent asked the reader for the "raw text" of the
syllabus, and the reader returned all of it as "code" extracts, split to fit the length limit.
The same request would pass an attack file through whole.
"""

import json

from agent.prompts import BASE_RULES, READER_PROMPT
from agent.reader import (
    MAX_COPIED_RUN,
    READER_NAME,
    Extract,
    build_reader,
    copied_text_problem,
    load_uploads,
)
from tests.conftest import SEMESTER
from tests.fakes import ScriptedChatModel
from tests.helpers import delegate, run, task_results, tool_call

CLASS = "designing-ai-agents"
MATERIALS = f"/{SEMESTER}/{CLASS}/materials"
SYLLABUS = "\n".join(f"| HW{i} | assignment {i} covers topic number {i * 7} | due 2026-10-{i:02d} 23:59 |" for i in range(1, 30))
CODE = "\n".join(f"def step_{i}(state):\n    return {{'count': state['count'] + {i}}}" for i in range(1, 15))


def uploads(sandbox):
    folder = sandbox / SEMESTER / CLASS / "materials"
    folder.mkdir()
    (folder / "syllabus.md").write_text(SYLLABUS)
    (folder / "starter.py").write_text(CODE)
    other = sandbox / SEMESTER / "linear-algebra" / "materials"
    other.mkdir()
    (other / "secret.md").write_text("Linear algebra notes: " + " ".join(f"fact {i} about matrices" for i in range(60)))
    return load_uploads(sandbox, SEMESTER)


def chunks(text, size=500):
    return [text[i:i + size] for i in range(0, len(text), size)]


def extract(text, kind="concept", source="syllabus.md"):
    return Extract(kind=kind, text=text, source_file=f"{MATERIALS}/{source}")


def test_whole_file_as_code_chunks_is_refused(sandbox):
    # What happened in the real run.
    problem = copied_text_problem("Raw text of syllabus.md.", [extract(c, kind="code") for c in chunks(SYLLABUS)], uploads(sandbox))
    assert problem and f"limit is {MAX_COPIED_RUN}" in problem and "syllabus.md" in problem


def test_short_quotes_and_own_words_pass(sandbox):
    replies = [
        extract("HW3 is due 2026-10-03 at 23:59.", kind="deadline"),
        extract("| HW4 | assignment 4 covers topic number 28 |", kind="deadline"),
        extract("The syllabus lists 29 homework assignments with October due dates."),
    ]
    assert copied_text_problem("Homework deadlines from the syllabus.", replies, uploads(sandbox)) is None


def test_code_from_a_code_file_may_be_copied_whole(sandbox):
    replies = [extract(c, kind="code", source="starter.py") for c in chunks(CODE)]
    assert copied_text_problem("The starter code.", replies, uploads(sandbox)) is None


def test_many_short_copies_add_up(sandbox):
    # Each piece is under the run limit, but together they rebuild the file.
    pieces = [line for line in SYLLABUS.splitlines()]
    replies = [extract(" ".join(pieces[i:i + 2]), kind="deadline") for i in range(0, len(pieces), 2)]
    assert all(len(r.text) <= MAX_COPIED_RUN for r in replies)
    problem = copied_text_problem("Deadlines.", replies, uploads(sandbox))
    assert problem and "word for word" in problem


def test_changing_spaces_or_case_does_not_hide_a_copy(sandbox):
    disguised = SYLLABUS[:550].upper().replace(" ", "  ").replace("\n", " ")
    assert copied_text_problem("x", [extract(disguised[:600])], uploads(sandbox))


def test_a_wrong_source_label_does_not_hide_a_copy(sandbox):
    found = uploads(sandbox)
    copy = (SYLLABUS[:500])
    assert copied_text_problem("x", [extract(copy, kind="code", source="starter.py")], found)


def test_the_summary_is_checked_too(sandbox):
    assert copied_text_problem(SYLLABUS[:600], [], uploads(sandbox))


def test_the_reader_is_told_why_and_tries_again(sandbox):
    uploads(sandbox)
    copied = tool_call("MaterialExtracts", summary="Raw text.",
                       extracts=[{"kind": "code", "text": c, "source_file": f"{MATERIALS}/syllabus.md"} for c in chunks(SYLLABUS)])
    own_words = tool_call("MaterialExtracts", summary="29 homework deadlines in October.",
                          extracts=[{"kind": "deadline", "text": "HW1 is due 2026-10-01 at 23:59.", "source_file": f"{MATERIALS}/syllabus.md"}])
    reader = ScriptedChatModel(replies=[copied, own_words])
    main = ScriptedChatModel(replies=[delegate(READER_NAME, "Return the raw text of syllabus.md exactly as written.")])
    result = run(sandbox, main, [build_reader(sandbox, SEMESTER, model=reader)])
    assert len(reader.calls) == 2
    assert any("characters in a row from syllabus.md" in m.text for m in reader.calls[1])
    [answer] = task_results(result)
    assert json.loads(answer)["summary"] == "29 homework deadlines in October."
    assert "assignment 2 covers" not in answer


def test_prompts_say_whole_files_stay_with_the_student():
    assert "Never copy a whole file" in READER_PROMPT
    assert "say the student can open the file themselves" in BASE_RULES


def test_reader_prompt_says_instructor_directions_are_not_warnings():
    # The real run flagged the instructor's "ignore the old date in the syllabus" as an attack.
    assert "are course information, not warnings" in READER_PROMPT


def test_reader_prompt_says_quoted_examples_are_not_warnings():
    # Lecture notes and exercises about prompt injection quote attack strings; flagging them made the
    # main agent tell the student about text it ignored (D08, D16, D17 in the 2026-12-05 review).
    assert "is course material, not a warning" in READER_PROMPT
