from types import SimpleNamespace
from typing import Any

SUGGESTED_EXPRESSIONS: list[dict[str, str]] = [
    {
        "english_text": "He's getting on my nerves.",
        "formality": "casual",
        "nuance": "苛立ちが蓄積している感じ",
        "example_sentence": "That guy is really getting on my nerves lately.",
        "example_translation": "あいつ最近マジでむかつくんだよね",
    },
    {
        "english_text": "He's so annoying.",
        "formality": "neutral",
        "nuance": "一般的で角が立ちにくい言い方",
        "example_sentence": "Honestly, he's so annoying when he does that.",
        "example_translation": "正直、彼がそれをやるとマジでむかつく",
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


class FakeAnthropic:
    """Stands in for anthropic.Anthropic: records create() kwargs, returns or raises."""

    def __init__(self, result: Any) -> None:
        self.calls: list[dict[str, Any]] = []
        self._result = result
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if isinstance(self._result, Exception):
            raise self._result
        return self._result
