"""Finds the class an upload belongs to, and the older upload it may replace. Suggestions only."""

import re
from pathlib import PurePath


def normalize_name(name: str) -> str:
    """The name without dates, copies, and versions: "HW3 (1) final_v2.pdf" -> "hw3"."""
    stem = PurePath(name).stem.lower()
    stem = re.sub(r"\(\d+\)|\d{4}[-_.]\d{1,2}[-_.]\d{1,2}", " ", stem)
    words = re.findall(r"[a-z0-9]+", stem)
    return "-".join(w for w in words if w not in {"copy", "final"} and not re.fullmatch(r"v\d+", w))


def similarity(a: str, b: str, size: int = 3) -> float:
    """Share of word runs that two texts have in common (exact, so no MinHash is needed at this scale)."""

    def shingles(text: str) -> set[tuple[str, ...]]:
        words = re.findall(r"\w+", text.lower())
        return {tuple(words[i : i + size]) for i in range(max(1, len(words) - size + 1))} if words else set()

    x, y = shingles(a), shingles(b)
    return len(x & y) / len(x | y) if x and y else 0.0


def verdict(same_name: bool, score: float) -> str:
    """"version", "maybe", or "new". The thresholds are from memory-design section 7.3."""
    if score >= 0.9 or (same_name and score >= 0.6):
        return "version"
    return "maybe" if score >= 0.3 else "new"


def guess_class(name: str, text: str, class_ids: list[str]) -> str | None:
    """The one class whose name is in the file name or near the top of the text, or None."""
    top = " ".join(re.findall(r"[a-z0-9]+", f"{name} {text[:3000]}".lower()))
    hits = [c for c in class_ids if f" {c.replace('-', ' ')} " in f" {top} "]
    return hits[0] if len(hits) == 1 else None
