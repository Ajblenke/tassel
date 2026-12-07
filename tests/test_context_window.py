"""Tests for the context window limit and percent (agent/context_window.py)."""

from agent.context_window import CONTEXT_LIMITS, _table, context_limit, context_pct, model_name, pct_note
from tests.fakes import ScriptedChatModel


class Named:
    """A stand-in model with a name and no profile."""

    profile = None

    def __init__(self, name: str):
        self.model_name = name


def test_the_profile_wins_over_the_table():
    model = ScriptedChatModel(profile={"max_input_tokens": 4_000})
    assert context_limit(model, table={"anything": 1}) == 4_000


def test_a_model_without_a_profile_takes_the_table_value_by_name():
    assert context_limit(Named("gpt-5.6-luna"), table={"gpt-5.6-luna": 1_050_000}) == 1_050_000
    assert context_limit(Named("openai:gpt-5.6-luna"), table={"gpt-5.6-luna": 7}) == 7
    assert context_limit(Named("unknown-model"), table={"gpt-5.6-luna": 7}) is None
    assert context_limit(ScriptedChatModel(), table={"gpt-5.6-luna": 7}) is None


def test_the_table_file_holds_the_default_models_window():
    assert CONTEXT_LIMITS.name == "context-limits.json"
    assert _table()["gpt-5.6-luna"] == 1_050_000


def test_the_installed_profile_of_the_default_model_has_its_window():
    from langchain_openai import ChatOpenAI
    model = ChatOpenAI(model="gpt-5.6-luna", api_key="not-used")
    assert model_name(model) == "gpt-5.6-luna"
    assert context_limit(model, table={}) == 1_050_000


def test_percent_and_note():
    assert context_pct(28_000, 200_000) == 14.0
    assert context_pct(100, None) is None and context_pct(None, 100) is None and context_pct(5, 0) is None
    assert pct_note(14.0) == "ctx 14%" and pct_note(1.234) == "ctx 1.2%" and pct_note(None) == ""
