"""Tests for token counting, the token_usage table, and the daily token limit (agent/usage.py)."""

import argparse
from datetime import date, datetime

import pytest
from langchain_core.messages import AIMessage

from agent.chat import positive_int
from agent.usage import count_tokens, limit_message, record_usage, summed, tokens_on
from tests.fakes import ScriptedChatModel


def reply(text, model, inp, out, cached=0, reasoning=0):
    return AIMessage(content=text, response_metadata={"model_name": model},
                     usage_metadata={"input_tokens": inp, "output_tokens": out, "total_tokens": inp + out,
                                     "input_token_details": {"cache_read": cached},
                                     "output_token_details": {"reasoning": reasoning}})


def counts(inp, out, cached=0, reasoning=0):
    return {"input_tokens": inp, "cached_input_tokens": cached, "output_tokens": out,
            "reasoning_tokens": reasoning, "total_tokens": inp + out}


def test_count_tokens_adds_up_each_model_call():
    main = ScriptedChatModel(replies=[reply("a", "main-model", 100, 10, cached=80, reasoning=4),
                                      reply("b", "main-model", 50, 5)])
    reader = ScriptedChatModel(replies=[reply("c", "reader-model", 30, 3)])
    with count_tokens() as usage:
        main.invoke("q1")
        main.invoke("q2")
        reader.invoke("q3")
    assert usage == {"main-model": counts(150, 15, cached=80, reasoning=4), "reader-model": counts(30, 3)}
    assert summed(usage) == counts(180, 18, cached=80, reasoning=4)


def test_calls_outside_the_block_are_not_counted():
    model = ScriptedChatModel(replies=[reply("a", "m", 10, 1), reply("b", "m", 20, 2)])
    model.invoke("before")
    with count_tokens() as usage:
        model.invoke("inside")
    assert usage == {"m": counts(20, 2)}


def test_no_usage_metadata_means_an_empty_count():
    with count_tokens() as usage:
        ScriptedChatModel().invoke("q")
    assert usage == {}
    assert summed(usage) == counts(0, 0)


def test_usage_is_recorded_per_student_and_day(tmp_path):
    db = tmp_path / "app.sqlite"
    turn = {"m": counts(90, 10)}
    record_usage(db, turn, student_id="s1", semester="fall-2026", class_id="linear-algebra",
                 at=datetime(2026, 12, 4, 9, 0))
    record_usage(db, turn, student_id="s1", semester="fall-2026", class_id="designing-ai-agents",
                 at=datetime(2026, 12, 4, 21, 0))
    record_usage(db, turn, student_id="s1", semester="fall-2026", class_id="linear-algebra",
                 at=datetime(2026, 12, 3, 9, 0))
    record_usage(db, turn, student_id="s2", semester="fall-2026", class_id="linear-algebra",
                 at=datetime(2026, 12, 4, 9, 0))
    assert tokens_on(db, "s1", date(2026, 12, 4)) == 200  # both classes, one day
    assert tokens_on(db, "s1", date(2026, 12, 3)) == 100
    assert tokens_on(db, "s3", date(2026, 12, 4)) == 0


def test_limit_warns_at_80_percent_and_stops_at_the_limit():
    assert limit_message(10_000, None) == (True, None)
    assert limit_message(7_999, 10_000) == (True, None)
    allowed, note = limit_message(8_000, 10_000)
    assert allowed and note.startswith("Note:") and "8,000 of your 10,000" in note
    allowed, note = limit_message(10_000, 10_000)
    assert not allowed and "--token-limit" in note


def test_a_failed_block_still_counts_the_calls_that_finished():
    model = ScriptedChatModel(replies=[reply("a", "m", 10, 1)])
    with pytest.raises(RuntimeError), count_tokens() as usage:
        model.invoke("q")
        raise RuntimeError("rate limit")
    assert usage == {"m": counts(10, 1)}


def test_token_limit_must_be_positive():
    assert positive_int("5000") == 5000
    for bad in ("0", "-1"):
        with pytest.raises(argparse.ArgumentTypeError):
            positive_int(bad)
