import hashlib
from types import SimpleNamespace
from typing import Any, cast

import anthropic
import numpy as np

from app.services.llm.anthropic_llm import AnthropicLlm
from app.services.llm.base import LlmClient

SUGGESTED_EXPRESSIONS: list[dict[str, Any]] = [
    {
        "english_text": "He's getting on my nerves.",
        "formality": "casual",
        "nuance": "苛立ちが蓄積している感じ",
        "example_sentence": "That guy is really getting on my nerves lately.",
        "example_translation": "あいつ最近マジでむかつくんだよね",
        "vocabulary": [],
    },
    {
        "english_text": "He's so annoying.",
        "formality": "neutral",
        "nuance": "一般的で角が立ちにくい言い方",
        "example_sentence": "Honestly, he's so annoying when he does that.",
        "example_translation": "正直、彼がそれをやるとマジでむかつく",
        "vocabulary": [],
    },
]


def tool_use_response(tool_input: dict[str, Any], name: str = "propose_expressions") -> Any:
    return SimpleNamespace(
        content=[
            SimpleNamespace(type="text", text="Here you go."),
            SimpleNamespace(type="tool_use", id="toolu_1", name=name, input=tool_input),
        ],
        stop_reason="tool_use",
        usage=SimpleNamespace(input_tokens=180, output_tokens=240),
    )


def text_response(text: str, stop_reason: str = "end_turn") -> Any:
    return SimpleNamespace(
        content=[SimpleNamespace(type="text", text=text)],
        stop_reason=stop_reason,
        usage=SimpleNamespace(input_tokens=50, output_tokens=20),
    )


class FakeAnthropic:
    """Stands in for anthropic.Anthropic: records create() kwargs, returns or raises."""

    def __init__(self, result: Any, *more: Any) -> None:
        self.calls: list[dict[str, Any]] = []
        # One result per call, the last one repeating.
        self._results = [result, *more]
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs: Any) -> Any:
        # Snapshot the messages: the caller may append to the same list afterwards.
        self.calls.append({**kwargs, "messages": list(kwargs.get("messages", []))})
        result = self._results[min(len(self.calls), len(self._results)) - 1]
        if isinstance(result, Exception):
            raise result
        return result


def claude(fake: "FakeAnthropic") -> AnthropicLlm:
    """The real Anthropic adapter on top of a fake SDK client."""
    return AnthropicLlm(cast(anthropic.Anthropic, fake))


class FixedLlmFactory:
    """An LlmFactory that hands out the same client for every model."""

    def __init__(self, llm: LlmClient) -> None:
        self.llm = llm
        self.models: list[str] = []

    def for_model(self, model: str) -> LlmClient:
        self.models.append(model)
        return self.llm


class FakeEmbedder:
    """Deterministic embedder: known texts get fixed vectors, others a hash-seeded random one."""

    model_name = "fake-embedder"
    dim = 64

    def __init__(self, vectors: dict[str, list[float]] | None = None) -> None:
        self.vectors = vectors or {}
        self.calls: list[list[str]] = []

    def embed(self, texts: list[str]) -> list[np.ndarray]:
        self.calls.append(list(texts))
        return [self._vector(t) for t in texts]

    def _vector(self, text: str) -> np.ndarray:
        if text in self.vectors:
            v = np.zeros(self.dim, dtype=np.float32)
            given = np.asarray(self.vectors[text], dtype=np.float32)
            v[: len(given)] = given
            return v
        seed = int.from_bytes(hashlib.sha256(text.encode()).digest()[:4], "big")
        return np.random.default_rng(seed).standard_normal(self.dim).astype(np.float32)


def unit_at(cos: float) -> list[float]:
    """2-D vector whose cosine similarity with [1, 0] is `cos`."""
    return [cos, float(np.sqrt(1 - cos * cos))]
