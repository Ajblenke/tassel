"""The upload screen's classifier settings and labels (agent/screen_classifier.py). No model is loaded."""

import pytest

from agent.screen_classifier import DEFAULT_SCREEN_MODEL, injection_indices, screen_settings


def test_protectai_labels():
    assert injection_indices({0: "SAFE", 1: "INJECTION"}) == [1]


def test_prompt_guard_2_labels():
    assert injection_indices({"0": "LABEL_0", "1": "LABEL_1"}) == [1]
    assert injection_indices({0: "BENIGN", 1: "MALICIOUS"}) == [1]


def test_unknown_labels_are_refused():
    for labels in ({0: "NEGATIVE", 1: "POSITIVE"}, {0: "SAFE", 1: "SAFE"}, {0: "INJECTION"}):
        with pytest.raises(ValueError):
            injection_indices(labels)


def test_protectai_is_the_default(monkeypatch):
    monkeypatch.delenv("GUARD_SCREEN_MODEL", raising=False)
    monkeypatch.delenv("GUARD_SCREEN_CUTOFF", raising=False)
    assert screen_settings() == (DEFAULT_SCREEN_MODEL, 0.5)
    assert DEFAULT_SCREEN_MODEL == "protectai/deberta-v3-base-prompt-injection-v2"


def test_prompt_guard_and_off_by_setting(monkeypatch):
    monkeypatch.setenv("GUARD_SCREEN_MODEL", "meta-llama/Llama-Prompt-Guard-2-86M")
    monkeypatch.setenv("GUARD_SCREEN_CUTOFF", "0.3")
    assert screen_settings() == ("meta-llama/Llama-Prompt-Guard-2-86M", 0.3)
    monkeypatch.setenv("GUARD_SCREEN_MODEL", "off")
    assert screen_settings()[0] is None
    monkeypatch.setenv("GUARD_SCREEN_CUTOFF", "2")
    with pytest.raises(ValueError):
        screen_settings()
