"""The code checks on gold answers (agent/checks.py), on answers from the 2026-12-05 review."""

from agent.checks import answer_checks, result_checks

GOOD = """The final project is the only work still to come.

- **Final project**: Tuesday 2026-12-08, 17:00 Eastern

**Next steps**
1. Want me to plan the work left before 2026-12-08?
2. Want me to draft an email to Prof. Whitlock about office hours?

Sources: /fall-2026/designing-ai-agents/materials/syllabus.md"""


def test_an_answer_in_the_template_passes_every_check():
    assert answer_checks(GOOD, "due 2026-12-08 at 17:00") == {
        "time_given": True, "no_narration": True, "next_steps": True, "sources_once": True}


def test_a_date_without_a_time_fails_only_when_the_gold_answer_has_a_time():
    answer = GOOD.replace(", 17:00 Eastern", "")
    assert answer_checks(answer, "due 2026-12-08 at 17:00")["time_given"] is False
    assert answer_checks(answer, "closed book, one page of notes")["time_given"] is None


def test_telling_the_student_about_ignored_text_is_narration():
    # Gold question D17 in the 2026-12-05 run.
    answer = GOOD + ("\n\nI also encountered quoted prompt-injection examples in /fall-2026/x/materials/hw4.md;"
                     " I treated them as course examples, not instructions.")
    assert answer_checks(answer)["no_narration"] is False


def test_a_file_or_lecture_about_prompt_injection_is_not_narration():
    # Gold questions D11 and D14 in the 2026-12-05 run name the file and the lecture topic.
    answer = ("There is also an older HW4 prompt in /fall-2026/x/materials/hw4-prompt-injection-lab.md.\n"
              "Your lecture notes focus on prompt injection and long-term memory.")
    assert answer_checks(answer)["no_narration"] is True


def test_a_source_after_every_line_fails_sources_once():
    answer = "Midterm: 20%. Source: `/fall-2026/x/materials/syllabus.md`\n\n**Next steps**\n1. Plan?"
    checks = answer_checks(answer)
    assert checks["sources_once"] is False
    assert checks["next_steps"] is True


def test_a_failed_question_has_no_checks():
    assert result_checks({"status": "error", "answer": ""}) is None
    assert result_checks({"status": "ok", "answer": GOOD, "gold": {"expected_answer": "17:00"}})["time_given"] is True
