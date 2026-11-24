"""Shared test setup: a tiny made-up semester folder in a temporary directory.

These are placeholder files for tests only, not the synthetic course data (Joseph's side).
"""

from pathlib import Path

import pytest

from agent.persona import PersonaFiles

SEMESTER = "fall-2026"


@pytest.fixture
def sandbox(tmp_path: Path) -> Path:
    semester = tmp_path / SEMESTER
    (semester / "designing-ai-agents").mkdir(parents=True)
    (semester / "linear-algebra").mkdir(parents=True)
    (semester / "AGENTS.md").write_text("SEMESTER RULE: cite the source file for every course fact.\n")
    (semester / "designing-ai-agents" / "AGENTS.md").write_text("CLASS PERSONA: agents tutor. Explain with LangGraph examples.\n")
    (semester / "linear-algebra" / "AGENTS.md").write_text("CLASS PERSONA: linear algebra tutor. Explain with matrices.\n")
    return tmp_path


@pytest.fixture
def persona_files(sandbox: Path) -> PersonaFiles:
    return PersonaFiles(root=sandbox, semester=SEMESTER)
