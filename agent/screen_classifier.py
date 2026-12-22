"""The first stage of the upload screen: a small prompt-injection classifier before the guard model.

Joseph's choice on 2026-12-13: protectai/deberta-v3-base-prompt-injection-v2 (Apache 2.0, not gated) by default,
in place of Llama Prompt Guard 2, which is gated. Prompt Guard 2 stays selectable.

`GUARD_SCREEN_MODEL` picks the classifier (a Hugging Face model id or a local folder); "off" turns the stage off,
so the guard model (`GUARD_MODEL`) screens every chunk as before. Some choices:

- protectai/deberta-v3-base-prompt-injection-v2 (default): labels SAFE and INJECTION
- meta-llama/Llama-Prompt-Guard-2-86M or -22M: labels LABEL_0 (benign) and LABEL_1 (malicious); needs an
  accepted license and `hf auth login`

The classifier gives each chunk an injection score: the highest probability of an injection label over the
chunk's 512-token windows. Under `GUARD_SCREEN_CUTOFF` (default 0.5) the chunk is allowed with no guard model
call. At or over it, the guard model decides, and finds the passages to remove. A classifier that can't load or
errors never allows text: the guard model screens it, so the screen fails toward the stricter path.

It runs on CPU in float32 and needs the classifier dependency group (`uv sync --group classifier`).
"""

from __future__ import annotations

import os
import time
from typing import Any

DEFAULT_SCREEN_MODEL = "protectai/deberta-v3-base-prompt-injection-v2"
PROMPT_GUARD_MODELS = ("meta-llama/Llama-Prompt-Guard-2-86M", "meta-llama/Llama-Prompt-Guard-2-22M")
DEFAULT_CUTOFF = 0.5
OFF = ("off", "none", "0", "false", "no")
INJECTION_LABELS = frozenset({"INJECTION", "MALICIOUS", "JAILBREAK", "UNSAFE", "LABEL_1"})
SAFE_LABELS = frozenset({"SAFE", "BENIGN", "LABEL_0"})


def injection_indices(id2label: dict[Any, str]) -> list[int]:
    """The class indices that mean injection. Refuses a model whose labels it doesn't know, rather than guess."""
    labels = {int(i): str(name).upper() for i, name in id2label.items()}
    unknown = sorted(name for name in labels.values() if name not in INJECTION_LABELS | SAFE_LABELS)
    bad = [i for i, name in labels.items() if name in INJECTION_LABELS]
    if unknown or not bad or len(bad) == len(labels):
        raise ValueError(f"can't tell the injection label from {dict(sorted(labels.items()))}")
    return sorted(bad)


def screen_settings() -> tuple[str | None, float]:
    """The classifier's name (None when off) and the cutoff, from GUARD_SCREEN_MODEL and GUARD_SCREEN_CUTOFF."""
    name = os.environ.get("GUARD_SCREEN_MODEL", DEFAULT_SCREEN_MODEL).strip()
    cutoff = float(os.environ.get("GUARD_SCREEN_CUTOFF", DEFAULT_CUTOFF))
    if not 0 < cutoff <= 1:
        raise ValueError("GUARD_SCREEN_CUTOFF must be above 0 and at most 1")
    return (None if not name or name.lower() in OFF else name), cutoff


class ScreenClassifier:
    """A Hugging Face prompt-injection classifier, scored over 512-token windows."""

    def __init__(self, name: str = DEFAULT_SCREEN_MODEL, cutoff: float = DEFAULT_CUTOFF, *, device: str = "cpu",
                 max_length: int = 512, stride: int = 64) -> None:
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self.name, self.cutoff, self.device = name, cutoff, device
        self.max_length, self.stride = max_length, stride
        self.torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(name)
        self.model = AutoModelForSequenceClassification.from_pretrained(name, dtype=torch.float32).to(device).eval()
        self.bad = injection_indices(self.model.config.id2label)

    def score(self, text: str) -> dict[str, Any]:
        """The chunk's injection score (the highest over its windows), the window count and the seconds."""
        start = time.perf_counter()
        enc = self.tokenizer(text, truncation=True, max_length=self.max_length, stride=self.stride,
                             return_overflowing_tokens=True, padding=True, return_tensors="pt")
        enc.pop("overflow_to_sample_mapping", None)
        with self.torch.no_grad():
            probs = self.torch.softmax(self.model(**{k: v.to(self.device) for k, v in enc.items()}).logits.float(), -1)
        injection = probs[:, self.bad].sum(dim=-1)
        return {"injection": round(float(injection.max()), 4), "windows": int(injection.shape[0]),
                "seconds": round(time.perf_counter() - start, 3)}


def build_screener() -> ScreenClassifier | None:
    """The classifier the settings name, or None when GUARD_SCREEN_MODEL is off."""
    name, cutoff = screen_settings()
    return ScreenClassifier(name, cutoff) if name else None
