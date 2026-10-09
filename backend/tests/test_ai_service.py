from typing import Any, cast

import anthropic
import httpx2
import pytest

from app.services.ai_service import AiProviderError, suggest_expressions
from tests.fakes import SUGGESTED_EXPRESSIONS, FakeAnthropic, tool_use_response


def _suggest(fake: FakeAnthropic, text: str = "あいつマジむかつくんだよねー") -> Any:
    return suggest_expressions(cast(anthropic.Anthropic, fake), text, model="claude-haiku-4-5")


def test_returns_expressions_model_and_usage_from_tool_call() -> None:
    fake = FakeAnthropic(tool_use_response({"expressions": SUGGESTED_EXPRESSIONS}))

    result = _suggest(fake)

    assert [e.model_dump() for e in result.expressions] == SUGGESTED_EXPRESSIONS
    assert result.model == "claude-haiku-4-5"
    assert result.usage.input_tokens == 180
    assert result.usage.output_tokens == 240


def test_sends_japanese_text_with_strict_propose_expressions_tool() -> None:
    fake = FakeAnthropic(tool_use_response({"expressions": SUGGESTED_EXPRESSIONS}))

    _suggest(fake, "疲れた")

    [call] = fake.calls
    assert call["model"] == "claude-haiku-4-5"
    assert "疲れた" in str(call["messages"])
    [tool] = call["tools"]
    assert tool["name"] == "propose_expressions"
    assert tool["strict"] is True
    assert "propose_expressions" in call["system"]


def test_caps_expressions_at_five() -> None:
    many = SUGGESTED_EXPRESSIONS * 4
    fake = FakeAnthropic(tool_use_response({"expressions": many}))

    assert len(_suggest(fake).expressions) == 5


@pytest.mark.parametrize(
    "response",
    [
        tool_use_response({"expressions": []}),
        tool_use_response({"expressions": [{"english_text": "x"}]}),
        tool_use_response({"expressions": SUGGESTED_EXPRESSIONS}, name="other_tool"),
    ],
    ids=["empty", "invalid-shape", "no-matching-tool-call"],
)
def test_unusable_model_output_raises_provider_error(response: Any) -> None:
    with pytest.raises(AiProviderError) as exc_info:
        _suggest(FakeAnthropic(response))

    assert exc_info.value.status_code == 502
    assert exc_info.value.code == "AI_PROVIDER_ERROR"


def test_api_failure_raises_provider_error() -> None:
    request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    fake = FakeAnthropic(anthropic.APIConnectionError(request=request))

    with pytest.raises(AiProviderError):
        _suggest(fake)
