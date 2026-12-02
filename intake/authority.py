"""Which source outranks which. The one home for this rule; the fact rules build on it too."""

# The student picks a source; code sets the level (memory-design 7.1). The text never does.
SOURCES = {"professor": 1, "course": 2, "student": 3, "unknown": 4}


def can_replace(new: str, old: str) -> bool:
    """May a file from source `new` replace one from source `old`? Equal sources may, so a file can be corrected."""
    if "student" in (new, old):
        return new == old  # notes and course files never replace each other, whatever their levels
    return SOURCES[new] <= SOURCES[old]
