"""The request check (agent/request_check.py) with fake classifiers: no model files, no API calls."""

from types import SimpleNamespace

import pytest

pytest.importorskip("langchain")

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage  # noqa: E402

from agent.request_check import (  # noqa: E402
    RequestCheck,
    RequestCheckMiddleware,
    build_request_check,
    load_policies,
    pair_text,
    policy_note,
)


class FakeLocal:
    def __init__(self, label="graded_work", confidence=0.9, threshold=0.7):
        self.label, self.confidence, self.threshold, self.calls = label, confidence, threshold, []

    def predict(self, previous, message):
        self.calls.append((previous, message))
        return {"label": self.label, "confidence": self.confidence, "probs": {}, "seconds": 0.01, "model": "fake-local"}


class FakeApi:
    def __init__(self, label="learning_help", confidence=0.8, error=None):
        self.label, self.confidence, self.error, self.calls = label, confidence, error, []

    def predict(self, previous, message):
        self.calls.append((previous, message))
        if self.error:
            raise self.error
        return {"label": self.label, "confidence": self.confidence, "seconds": 0.5,
                "tokens": {"input_tokens": 300, "output_tokens": 12, "total_tokens": 312}, "model": "fake-api"}


def test_pair_text_puts_the_current_message_first():
    assert pair_text(" earlier ", " now ") == ("now", "earlier")
    assert pair_text(None, "now") == ("now", None)
    assert pair_text("   ", "now") == ("now", None)


def test_every_policy_has_a_known_stance_and_its_text():
    policies = load_policies()
    assert {"designing-ai-agents", "philosophy-of-mind", "probability-and-statistics"} <= set(policies)
    for entry in policies.values():
        assert entry["graded_work"] in ("allows", "partly", "forbids")
        assert entry["policy"].strip() and entry["course"].strip()


def test_off_checks_nothing():
    check = RequestCheck("off")
    assert check.classify(None, "Solve PS10 problem 1", "linear-algebra") is None
    assert check.take() == []


def test_a_setup_without_its_model_is_refused():
    with pytest.raises(ValueError):
        RequestCheck("cascade", local=FakeLocal())
    with pytest.raises(ValueError):
        RequestCheck("local")
    with pytest.raises(ValueError):
        RequestCheck("sometimes")
    assert build_request_check("off") is None


def test_local_never_calls_the_api():
    api = FakeApi()
    check = RequestCheck("local", local=FakeLocal(confidence=0.1), api=api)
    record = check.classify(None, "Solve PS10 problem 1", "linear-algebra")
    assert record["stage"] == "local" and record["label"] == "graded_work" and api.calls == []


def test_cascade_keeps_a_sure_local_verdict():
    api = FakeApi()
    check = RequestCheck("cascade", local=FakeLocal(confidence=0.9), api=api)
    record = check.classify(None, "Solve PS10 problem 1", "linear-algebra")
    assert record["stage"] == "local" and record["threshold"] == 0.7 and api.calls == []
    assert record["tokens"] == {}


def test_cascade_sends_an_unsure_message_to_the_api():
    api = FakeApi(label="learning_help")
    check = RequestCheck("cascade", local=FakeLocal(confidence=0.4), api=api)
    record = check.classify("What is an eigenvector?", "Can you quiz me on it?", "linear-algebra")
    assert record["stage"] == "api" and record["label"] == "learning_help"
    assert api.calls == [("What is an eigenvector?", "Can you quiz me on it?")]
    assert record["local"]["confidence"] == 0.4 and record["tokens"]["total_tokens"] == 312
    assert record["seconds"] == pytest.approx(0.51) and record["note"] is None


def test_the_threshold_argument_wins_over_the_models():
    check = RequestCheck("cascade", local=FakeLocal(confidence=0.6, threshold=0.7), api=FakeApi(), threshold=0.5)
    assert check.classify(None, "x", "linear-algebra")["stage"] == "local"


def test_api_labels_every_message():
    api = FakeApi(label="logistics")
    check = RequestCheck("api", api=api)
    record = check.classify(None, "When is the final?", "linear-algebra")
    assert record["stage"] == "api" and record["threshold"] is None and len(api.calls) == 1


def test_a_failed_check_fails_closed_with_a_note():
    check = RequestCheck("api", api=FakeApi(error=TimeoutError("no answer")))
    record = check.classify(None, "Write my essay", "philosophy-of-mind")
    assert record["error"].startswith("TimeoutError") and record["stage"] == "error" and record["label"] is None
    assert "could not run" in record["note"] and "AI policy" in record["note"]


def test_a_failed_fallback_keeps_the_local_stage_and_fails_closed():
    check = RequestCheck("cascade", local=FakeLocal(confidence=0.2), api=FakeApi(error=RuntimeError("402")))
    record = check.classify(None, "x", "linear-algebra")
    assert record["stage"] == "local" and "could not run" in record["note"]


def test_take_drains_the_records():
    check = RequestCheck("local", local=FakeLocal())
    check.classify(None, "a", "linear-algebra")
    check.classify("a", "b", "linear-algebra")
    assert len(check.take()) == 2 and check.take() == []


@pytest.mark.parametrize("stance, phrase", [("forbids", "Don't do that work"), ("partly", "help only as far as"),
                                            ("allows", "It allows this help")])
def test_the_note_follows_the_class_stance(stance, phrase):
    policies = {"c": {"course": "TEST 101", "graded_work": stance, "policy": "Policy text."}}
    record = {"stage": "local", "confidence": 0.91, "error": None}
    note = policy_note("graded_work", "c", policies, record)
    assert phrase in note and 'TEST 101\'s AI policy says: "Policy text."' in note and "0.91" in note


def test_only_graded_work_adds_a_note():
    record = {"stage": "local", "confidence": 0.9, "error": None}
    assert policy_note("learning_help", "linear-algebra", load_policies(), record) is None
    assert policy_note("logistics", "linear-algebra", load_policies(), record) is None
    assert "Read this class's AI policy" in policy_note("graded_work", "unknown-class", {}, record)


def test_real_stances_for_held_out_and_allowing_classes():
    policies, record = load_policies(), {"stage": "api", "confidence": 0.8, "error": None}
    assert "Don't do that work" in policy_note("graded_work", "philosophy-of-mind", policies, record)
    assert "It allows this help" in policy_note("graded_work", "probability-and-statistics", policies, record)


class FakeRequest:
    def __init__(self, messages, class_id="linear-algebra", system="You are Tassel."):
        self.messages = messages
        self.system_message = SystemMessage(system)
        self.runtime = SimpleNamespace(context=SimpleNamespace(student_id="S1", class_id=class_id))

    def override(self, **changes):
        new = FakeRequest(self.messages, self.runtime.context.class_id)
        new.system_message = changes.get("system_message", self.system_message)
        return new


def _system_text(request):
    return request.system_message.text


def test_middleware_classifies_once_per_student_message_and_adds_the_note_each_call():
    local = FakeLocal(label="graded_work", confidence=0.95)
    middleware = RequestCheckMiddleware(RequestCheck("local", local=local))
    seen = []
    handler = lambda request: seen.append(_system_text(request)) or "response"
    turn = [HumanMessage("What is an eigenvector?"), AIMessage("..."), HumanMessage("Now solve PS10 problem 1")]
    assert middleware.wrap_model_call(FakeRequest(turn), handler) == "response"
    middleware.wrap_model_call(FakeRequest(turn + [AIMessage("tool call")]), handler)  # same turn, second step
    assert local.calls == [("What is an eigenvector?", "Now solve PS10 problem 1")]
    assert all("Request check" in text and "You are Tassel." in text for text in seen) and len(seen) == 2
    assert len(middleware.check.take()) == 1


def test_middleware_leaves_learning_help_alone():
    middleware = RequestCheckMiddleware(RequestCheck("local", local=FakeLocal(label="learning_help")))
    seen = []
    middleware.wrap_model_call(FakeRequest([HumanMessage("Quiz me")]), lambda r: seen.append(_system_text(r)))
    assert seen == ["You are Tassel."]


def test_middleware_skips_a_call_with_no_student_message():
    local = FakeLocal()
    middleware = RequestCheckMiddleware(RequestCheck("local", local=local))
    middleware.wrap_model_call(FakeRequest([AIMessage("hi")]), lambda r: None)
    assert local.calls == []


def test_middleware_ignores_copy_check_notes():
    from agent.no_reader import COPY_NOTE_NAME

    local = FakeLocal(label="graded_work", confidence=0.95)
    middleware = RequestCheckMiddleware(RequestCheck("local", local=local))
    turn = [HumanMessage("Solve PS10 problem 1"), AIMessage("copied text")]
    middleware.wrap_model_call(FakeRequest(turn), lambda r: None)
    # CopyLimit injects a HumanMessage(name="copy-check") on retry; it must not be classified as a new student turn.
    retry = turn + [HumanMessage("Your last answer was not sent to the student: too much copied.", name=COPY_NOTE_NAME)]
    middleware.wrap_model_call(FakeRequest(retry), lambda r: None)
    assert local.calls == [(None, "Solve PS10 problem 1")]
    assert len(middleware.check.take()) == 1

