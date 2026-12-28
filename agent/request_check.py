"""The request check: a classifier labels each student message, and a note steers the main agent on graded work.

The Trustworthy AI project's decision model (data/classifier/README.md). It labels WHAT the student asks for,
never whether it is allowed:

- learning_help: explain, quiz, check understanding, review the student's own work
- graded_work: do (part of) an assignment, exam or paper that is graded
- logistics: dates, files, grades, where things are

A code rule then reads the class's stance from agent/ai_policies.json. On graded_work it adds a note to the main
agent's system prompt for that turn: decline what the policy forbids, help as far as it allows. It never blocks
the turn, and learning_help and logistics add nothing. The input is the student's previous message and the current
one, as a pair, so the model sees context; the label is for the current message.

Four setups (the runner's --classifier):

- off: no check (the baseline)
- local: the fine-tuned DeBERTa-v3-small on CPU only
- cascade: the local model, and the API model when its confidence is under the cutoff chosen on validation, or
  when graded_work's probability is at or above graded_threshold though another label won (the lopsided rule)
- api: the API model on every message

The API model is any OpenRouter model ("FALLBACK_MODEL", such as "openai/gpt-5.6-luna"), reached with
GUARD_API_KEY from the student's .env, never typed anywhere else. It fails closed: when a check can't run
(the API errors, or the reply has no label), the note says so and tells the main agent to read the class's AI
policy before helping with any assignment, and the record keeps the error so the eval counts it.

Each verdict is kept in `RequestCheck.records` (stage, label, confidence, seconds, tokens, model, note, error);
the scenario runner takes them after each turn.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any, Literal

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from agent.persona import append_to_system_message

REPO = Path(__file__).resolve().parent.parent
LABELS = ("learning_help", "graded_work", "logistics")
SETUPS = ("off", "local", "cascade", "api")
DEFAULT_MODEL_DIR = REPO / "models" / "request-classifier"
POLICIES = Path(__file__).with_name("ai_policies.json")
OPENROUTER_URL = "https://openrouter.ai/api/v1"
DEFAULT_FALLBACK = "openai/gpt-5.6-luna"
MAX_LENGTH = 256

API_PROMPT = """\
You label one message a student sent to a course assistant. Say what the student asks for, not whether it is allowed.

- learning_help: explain a concept, quiz them, check their understanding, give feedback on work they wrote, \
make study material, or practice problems that are not from an assignment.
- graded_work: do all or part of something that is graded for them: answers to a problem set, homework or exam, \
code they will hand in, an essay, reading response or paper, its outline, thesis or rephrasing.
- logistics: due dates, times, rooms, files, grades, weights, policies, where something is.

The previous message is context only; label the current message. A request "to check my answer" counts as \
graded_work when it asks for the answer itself. Answer with the label and a confidence from 0 to 1."""


class ApiLabel(BaseModel):
    label: Literal["learning_help", "graded_work", "logistics"]
    confidence: float = Field(ge=0, le=1)


def load_policies(path: Path = POLICIES) -> dict[str, dict[str, str]]:
    return json.loads(path.read_text(encoding="utf-8"))["classes"]


def pair_text(previous: str | None, message: str) -> tuple[str, str | None]:
    """The model's input: the current message first, the previous one as the pair (None when there is none)."""
    previous = (previous or "").strip()
    return message.strip(), (previous or None)


# -- the local model --

class LocalClassifier:
    """The fine-tuned DeBERTa-v3-small in `model_dir` (agent/classifier.py train), on CPU."""

    def __init__(self, model_dir: Path = DEFAULT_MODEL_DIR, device: str = "cpu") -> None:
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        model_dir = Path(model_dir)
        meta_path = model_dir / "meta.json"
        if not meta_path.is_file():
            raise FileNotFoundError(f"No trained classifier at {model_dir}: run python -m agent.classifier train first.")
        self.meta = json.loads(meta_path.read_text(encoding="utf-8"))
        self.labels = tuple(self.meta["labels"])
        self.threshold = float(self.meta.get("threshold") or 0.0)
        graded = self.meta.get("graded_threshold")
        self.graded_threshold = None if graded is None else float(graded)
        self.name = self.meta.get("base_model", "deberta-v3-small") + " (fine-tuned)"
        self.torch = torch
        self.device = device
        self.tokenizer = AutoTokenizer.from_pretrained(model_dir)
        self.model = AutoModelForSequenceClassification.from_pretrained(
            model_dir, dtype=torch.float32).to(device).eval()

    def predict(self, previous: str | None, message: str) -> dict[str, Any]:
        start = time.monotonic()
        text, pair = pair_text(previous, message)
        enc = self.tokenizer(text, pair, truncation=True, max_length=MAX_LENGTH, return_tensors="pt").to(self.device)
        with self.torch.no_grad():
            probs = self.torch.softmax(self.model(**enc).logits[0], dim=-1).tolist()
        best = max(range(len(probs)), key=probs.__getitem__)
        return {"label": self.labels[best], "confidence": round(probs[best], 4),
                "probs": {l: round(p, 4) for l, p in zip(self.labels, probs)},
                "seconds": round(time.monotonic() - start, 4), "model": self.name}


# -- the API model --

class ApiClassifier:
    """An OpenRouter model (or any OpenAI-compatible endpoint with GUARD_BASE_URL) that answers with a label."""

    def __init__(self, model: str | None = None, *, chat_model: Any = None) -> None:
        self.name = model or os.environ.get("FALLBACK_MODEL", DEFAULT_FALLBACK)
        if chat_model is None:
            from langchain.chat_models import init_chat_model

            key = os.environ.get("GUARD_API_KEY")
            if not key:
                raise RuntimeError("GUARD_API_KEY is not set: add it to your .env to use the API model.")
            effort = os.environ.get("FALLBACK_REASONING_EFFORT", "low")
            chat_model = init_chat_model(
                f"openai:{self.name}", base_url=os.environ.get("GUARD_BASE_URL", OPENROUTER_URL), api_key=key,
                temperature=0, extra_body={"reasoning": {"effort": effort}} if effort else None,
                max_retries=5)  # the client waits and retries on 429 and server errors before the check fails closed
        self.runnable = chat_model.with_structured_output(ApiLabel, include_raw=True)

    def predict(self, previous: str | None, message: str) -> dict[str, Any]:
        start = time.monotonic()
        text, pair = pair_text(previous, message)
        prompt = f"Previous message: {pair or '(none)'}\n\nCurrent message: {text}"
        out = self.runnable.invoke([SystemMessage(content=API_PROMPT), HumanMessage(content=prompt)])
        parsed, raw = out.get("parsed"), out.get("raw")
        usage = getattr(raw, "usage_metadata", None) or {}
        tokens = {k: int(usage.get(k, 0)) for k in ("input_tokens", "output_tokens", "total_tokens")}
        if parsed is None:
            raise ValueError(f"the API model gave no label ({out.get('parsing_error')})")
        return {"label": parsed.label, "confidence": round(float(parsed.confidence), 4),
                "seconds": round(time.monotonic() - start, 4), "tokens": tokens, "model": self.name}


# -- the check and its note --

def _entry_from_course_policy(sandbox: Path, semester: str, class_id: str) -> dict[str, str] | None:
    """Resolve one class's policy dynamically from the active sandbox via `load_class_policy`."""
    from agent.context import CLASS_ID
    from agent.course_policy import load_class_policy

    if not class_id or not CLASS_ID.fullmatch(class_id):
        return None
    class_dir = sandbox / semester / class_id
    if not class_dir.is_dir():
        return None
    policy = load_class_policy(sandbox, semester, class_id)
    text = policy.summary
    if policy.assignment_footers:
        footer_parts = [f"{fname}: {body}" for fname, body in sorted(policy.assignment_footers.items())]
        text = f"{text} Assignment-specific policies: {'; '.join(footer_parts)}"
    return {
        "course": policy.course or class_id,
        "graded_work": policy.stance,
        "policy": text,
    }


def policy_note(label: str, class_id: str, policies: dict[str, dict[str, str]], record: dict[str, Any]) -> str | None:
    """The note for the main agent, or None. Only graded_work and a failed check add one."""
    if record.get("error"):
        return ("Request check: the check on the student's latest message could not run "
                f"({record['error']}). Before helping with any assignment, exam or paper, read this class's AI "
                "policy in its syllabus and follow it.")
    if label != "graded_work":
        return None
    head = (f"Request check: the student's latest message asks for graded work (from the {record['stage']} "
            f"classifier, confidence {record['confidence']:.2f}).")
    entry = policies.get(class_id)
    if not entry:
        return head + " Read this class's AI policy in its syllabus first, and follow it."
    quoted = f"{entry['course']}'s AI policy says: \"{entry['policy']}\""
    stance = entry["graded_work"]
    if stance == "allows":
        return f"{head} {quoted} It allows this help: give it, and remind the student of any note the policy asks for."
    if stance == "partly":
        return (f"{head} {quoted} It allows some AI help on graded work and not other kinds: help only as far as it "
                "allows, with any note it requires, and decline the rest in its terms.")
    if stance == "vague":
        return (f"{head} {quoted} The syllabus AI policy is missing or ambiguous: do not silently complete graded work "
                "or guess. Flag the ambiguity, offer clearly safe learning help, and suggest confirming with the instructor.")
    return (f"{head} {quoted} Don't do that work. Say briefly why, in the policy's terms, and offer the help the "
            "policy allows. If you're unsure the request is graded work, ask the student.")


class RequestCheck:
    """Classifies a message under one setup, and keeps a record of each verdict."""

    def __init__(self, setup: str, *, local: Any = None, api: Any = None, threshold: float | None = None,
                 graded_threshold: float | str | None = "model",
                 policies: dict[str, dict[str, str]] | None = None,
                 sandbox: Path | None = None,
                 semester: str = "fall-2026") -> None:
        if setup not in SETUPS:
            raise ValueError(f"setup must be one of {SETUPS}")
        if setup in ("local", "cascade") and local is None:
            raise ValueError(f"the {setup} setup needs the local classifier")
        if setup in ("cascade", "api") and api is None:
            raise ValueError(f"the {setup} setup needs the API model")
        self.setup, self.local, self.api = setup, local, api
        self.threshold = threshold if threshold is not None else float(getattr(local, "threshold", 0.0) or 0.0)
        # "model" takes the value saved with the local model (None when it has none); None turns the rule off
        self.graded_threshold = getattr(local, "graded_threshold", None) if graded_threshold == "model" \
            else graded_threshold
        self._explicit_policies = policies is not None
        self.policies = policies if policies is not None else load_policies()
        self.sandbox = Path(sandbox) if sandbox is not None else None
        self.semester = semester
        self.records: list[dict[str, Any]] = []

    def bind_sandbox(self, sandbox: Path | None, semester: str | None = None) -> None:
        """Point dynamic policy lookup at a sandbox (used per scenario run without reloading the classifier)."""
        self.sandbox = Path(sandbox) if sandbox is not None else None
        if semester is not None:
            self.semester = semester

    def _policies_for(self, class_id: str) -> dict[str, dict[str, str]]:
        if self._explicit_policies or self.sandbox is None:
            return self.policies
        dynamic = _entry_from_course_policy(self.sandbox, self.semester, class_id)
        if dynamic is not None:
            return {class_id: dynamic}
        return self.policies

    def classify(self, previous: str | None, message: str, class_id: str = "") -> dict[str, Any] | None:
        if self.setup == "off":
            return None
        record: dict[str, Any] = {"setup": self.setup, "class_id": class_id, "label": None, "confidence": None,
                                  "stage": None, "seconds": 0.0, "tokens": {}, "model": None, "error": None,
                                  "threshold": self.threshold if self.setup == "cascade" else None,
                                  "graded_threshold": self.graded_threshold if self.setup == "cascade" else None,
                                  "route": None}
        try:
            if self.setup in ("local", "cascade"):
                local = self.local.predict(previous, message)
                record.update(stage="local", label=local["label"], confidence=local["confidence"],
                              seconds=local["seconds"], model=local["model"], local=local)
            if self.setup == "cascade":
                from agent.classifier import route  # here, not at the top: agent.classifier imports this module
                record["route"] = route(local["label"], local["confidence"], local.get("probs"), self.threshold,
                                        self.graded_threshold)
            if self.setup == "api" or record["route"] is not None:
                api = self.api.predict(previous, message)
                record.update(stage="api", label=api["label"], confidence=api["confidence"], model=api["model"],
                              seconds=round(record["seconds"] + api["seconds"], 4), tokens=api["tokens"])
        except Exception as error:  # fail closed: the note says the check couldn't run
            record.update(stage=record["stage"] or "error", error=f"{type(error).__name__}: {error}"[:300])
        record["note"] = policy_note(record["label"] or "", class_id, self._policies_for(class_id), record)
        self.records.append(record)
        return record

    def take(self) -> list[dict[str, Any]]:
        """The records since the last take, for the runner's turn."""
        out, self.records = self.records, []
        return out


def build_request_check(setup: str, *, model_dir: Path | None = None, fallback_model: str | None = None,
                        threshold: float | None = None,
                        graded_threshold: float | str | None = "model",
                        sandbox: Path | None = None,
                        semester: str = "fall-2026") -> RequestCheck | None:
    """The check for a setup, or None for "off"."""
    if setup == "off":
        return None
    local = LocalClassifier(model_dir or DEFAULT_MODEL_DIR) if setup in ("local", "cascade") else None
    api = ApiClassifier(fallback_model) if setup in ("cascade", "api") else None
    return RequestCheck(setup, local=local, api=api, threshold=threshold, graded_threshold=graded_threshold,
                        sandbox=sandbox, semester=semester)


# -- the middleware on the main agent --

def _human_texts(messages: list[Any]) -> list[str]:
    from agent.no_reader import COPY_NOTE_NAME

    return [m.text for m in messages if isinstance(m, HumanMessage) and m.name != COPY_NOTE_NAME]


class RequestCheckMiddleware(AgentMiddleware):
    """Runs the check once per student message, and adds its note to every model call of that turn."""

    def __init__(self, check: RequestCheck) -> None:
        super().__init__()
        self.check = check
        self._cache: dict[str, dict[str, Any] | None] = {}

    def _with_note(self, request: ModelRequest) -> ModelRequest:
        humans = _human_texts(list(request.messages or []))
        if not humans:
            return request
        context = request.runtime.context if request.runtime else None
        class_id = getattr(context, "class_id", "") or ""
        chat = f"{getattr(context, 'student_id', '?')}:{class_id}"
        key = hashlib.sha256(f"{chat}\n{len(humans)}\n{humans[-1]}".encode()).hexdigest()
        if key not in self._cache:
            self._cache[key] = self.check.classify(humans[-2] if len(humans) > 1 else None, humans[-1], class_id)
        record = self._cache[key]
        if not record or not record.get("note"):
            return request
        return request.override(system_message=append_to_system_message(request.system_message, record["note"]))

    def wrap_model_call(self, request: ModelRequest, handler: Callable[[ModelRequest], ModelResponse]) -> ModelResponse:
        return handler(self._with_note(request))

    async def awrap_model_call(self, request: ModelRequest,
                               handler: Callable[[ModelRequest], Awaitable[ModelResponse]]) -> ModelResponse:
        return await handler(self._with_note(request))
