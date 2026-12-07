"""Which source outranks which. The one home for this rule; the fact rules build on it too."""

# The student picks a source; code sets the level (memory-design 7.1). The text never does.
SOURCES = {"professor": 1, "course": 2, "student": 3, "unknown": 4}

# Which file wins when two files disagree, strongest first. The student's notes rank below every other file
# (decision "Who sets a source level"), so this is not the order of the levels above.
STRONGEST_FIRST = ("professor", "course", "unknown", "student")


def can_replace(new: str, old: str) -> bool:
    """May a file from source `new` replace one from source `old`? Equal sources may, so a file can be corrected."""
    if "student" in (new, old):
        return new == old  # notes and course files never replace each other, whatever their levels
    return SOURCES[new] <= SOURCES[old]


def can_lower(new: str, old: str) -> bool:
    """May the student change a saved file from source `old` to `new`? Only to give it less power (decision "Who sets a source level").

    Marking a file as the student's notes always takes power away: notes never replace other files.
    Notes never change back, since any other source could then replace files. Raising a level is code's job, never the student's.
    """
    if new == old or old == "student":
        return False
    return new == "student" or SOURCES[new] > SOURCES[old]
