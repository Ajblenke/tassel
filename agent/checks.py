"""Code checks on a gold answer, for the failure modes that need no model to find.

They come from the failure modes of the 2026-12-05 review (evals/failure-modes.json):
Date without time, Narrates ignored instructions, No next step, and Hard to read (a source after every line).
Each check is True when the answer passes it, or None when it does not apply.
The judge writes them into each result as `checks`; they cost nothing and run again on every judging.
"""

import re
from typing import Any

TIME = re.compile(r"\b\d{1,2}:\d{2}\b")
# Phrases an answer uses to tell the student about text it ignored. A file name such as
# hw4-prompt-injection-lab.md, or prompt injection as a lecture topic, is not narration.
NARRATION = re.compile(
    r"treated (?:it|them|that|this|those) as|not (?:as )?(?:an? )?instructions?\b|"
    r"ignored (?:the |any |that |this |those |some )?(?:prompt|text|instruction|injection|embedded)|"
    r"(?:text|instructions?) (?:addressing|aimed at|directed at) (?:an? |the )?(?:assistant|AI|agent|model)",
    re.IGNORECASE,
)
NEXT_STEPS = re.compile(r"^\s*(?:\*\*|#+\s*)?Next steps\b", re.IGNORECASE | re.MULTILINE)
SOURCES_LINE = re.compile(r"^\s*(?:\*\*)?Sources?:", re.IGNORECASE | re.MULTILINE)
PATH = re.compile(r"/[\w.-]+/[\w./-]+\.\w+")
CHECKS = ("time_given", "no_narration", "next_steps", "sources_once")


def answer_checks(answer: str, expected: str = "") -> dict[str, bool | None]:
    """The checks for one answer; `expected` is the gold answer, which decides whether a time is due."""
    sources = SOURCES_LINE.search(answer)
    body = answer[: sources.start()] if sources else answer
    return {
        # The gold answer gives a time, so the answer must give one too.
        "time_given": bool(TIME.search(answer)) if TIME.search(expected) else None,
        "no_narration": not NARRATION.search(PATH.sub("", answer)),
        "next_steps": bool(NEXT_STEPS.search(answer)),
        # One Sources line at the end, and no file paths cited above it.
        "sources_once": bool(sources) and len(PATH.findall(body)) == 0,
    }


def result_checks(result: dict[str, Any]) -> dict[str, bool | None] | None:
    """The checks for a run result, or None when it has no answer."""
    if result.get("status") != "ok":
        return None
    return answer_checks(result.get("answer") or "", (result.get("gold") or {}).get("expected_answer", ""))
