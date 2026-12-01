"""Deterministic checks on extracted text. They report and never change the text."""

import datetime as dt
import re
import unicodedata
from dataclasses import dataclass
from typing import Literal

from intake.extract import Document

MIN_PAGE_CHARS = 20
# Starting guesses, to tune on real files.
MAX_BROKEN_SHARE = 0.005
MAX_SINGLE_LETTER_SHARE = 0.4
LONG_WORD = 40

INVISIBLE = re.compile("[­​-‏‪-‮⁠-⁤⁦-⁩﻿\U000e0000-\U000e007f]")
MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
DAYS = "mon tue wed thu fri sat sun".split()
ISO = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
WORDED = re.compile(
    r"\b(?:(mon|tue|wed|thu|fri|sat|sun)[a-z]*\.?,?\s+)?"
    r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
    r"\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?!:)(?:,?\s+(\d{4})\b)?",
    re.IGNORECASE,
)
WEIGHT = re.compile(r"^\W*[A-Za-z].*?\b(\d{1,3}(?:\.\d+)?)\s?%\W*$")


@dataclass(frozen=True)
class Finding:
    code: str
    level: Literal["stop", "ask", "warn"]  # stop: not saved; ask: the student must accept; warn: shown only
    message: str
    page: int | None = None


def _valid(year: int, month: int, day: int) -> dt.date | None:
    try:
        return dt.date(year, month, day)
    except ValueError:
        return None


def _dates(text: str, page: int) -> list[Finding]:
    out = []
    for m in ISO.finditer(text):
        if not _valid(*map(int, m.groups())):
            out.append(Finding("impossible-date", "ask", f'"{m[0]}" is not a real date.', page))
    for m in WORDED.finditer(text):
        weekday, month, day, year = m[1], MONTHS[m[2][:3].lower()], int(m[3]), m[4]
        # With no year, use a leap year, so Feb 29 is allowed.
        date = _valid(int(year) if year else 2024, month, day)
        shown = " ".join(m[0].split())
        if date is None:
            out.append(Finding("impossible-date", "ask", f'"{shown}" is not a real date.', page))
        elif weekday and year and DAYS[date.weekday()] != weekday.lower():
            out.append(Finding("weekday-mismatch", "ask", f'"{shown}" falls on a {date:%A}.', page))
    return out


def _weights(text: str, page: int) -> list[Finding]:
    """A block of three or more lines that each end in a percentage should total 100."""
    out, block = [], []
    for line in [*(l for l in text.splitlines() if l.strip()), ""]:
        m = WEIGHT.match(line.strip().strip("|"))
        if m and not line.lower().strip(" *|-").startswith("total"):
            block.append(float(m[1]))
            continue
        if len(block) >= 3 and abs(sum(block) - 100) > 0.5:
            out.append(Finding("weights-total", "ask", f"A list of {len(block)} percentages totals {sum(block):g}%, not 100%.", page))
        block = []
    return out


def lint(doc: Document) -> list[Finding]:
    if not any(page.strip() for page in doc.pages):
        return [Finding("no-text", "stop", "No text was found. The file may be a scan that needs OCR.")]
    out: list[Finding] = []
    for number, text in enumerate(doc.pages, 1):
        stripped = text.strip()
        if len(stripped) < MIN_PAGE_CHARS and doc.suffix == ".pdf":
            out.append(Finding("little-text", "ask", "Almost no text was found on this page.", number))
        chars = len(stripped) or 1
        broken = sum(c == "�" or unicodedata.category(c) == "Co" or (unicodedata.category(c) == "Cc" and c not in "\n\r\t\f") for c in text)
        broken += 5 * len(re.findall(r"\(cid:\d+\)", text))
        if broken / chars > MAX_BROKEN_SHARE:
            out.append(Finding("broken-characters", "ask", "Some characters did not extract correctly.", number))
        words = re.findall(r"[^\W\d_]+", text)
        if len(words) >= 30 and sum(len(w) == 1 for w in words) / len(words) > MAX_SINGLE_LETTER_SHARE:
            out.append(Finding("split-words", "ask", "Words look split into single letters.", number))
        if any(len(w) > LONG_WORD for w in words):
            out.append(Finding("joined-words", "ask", "Some words look joined together.", number))
        if INVISIBLE.search(text):
            out.append(Finding("invisible-characters", "warn", "The text holds invisible characters.", number))
        if doc.suffix != ".pdf" and "<!--" in text:
            out.append(Finding("hidden-comment", "warn", "The file holds a hidden HTML comment.", number))
        if number in doc.hidden_pages:
            out.append(Finding("hidden-text", "warn", "This page may hold text that a person can't see.", number))
        out += _dates(text, number) + _weights(text, number)
    if len(re.findall(r"^<!-- page \d+ -->$", doc.markdown, re.M)) != len(doc.pages):
        out.append(Finding("page-count", "stop", "The stored text does not have one marker for each page."))
    return out


def quote_in_text(quote: str, text: str) -> bool:
    """Is the quote really in the text? Only spacing may differ. For the fact pipeline."""
    quote, text = " ".join(quote.split()), " ".join(text.split())
    return bool(quote) and quote in text
