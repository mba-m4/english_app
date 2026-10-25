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


VOCABULARY = [
    {
        "surface": "getting on my nerves",
        "headword": "get on someone's nerves",
        "kind": "idiom",
        "part_of_speech": "phrase",
        "meaning_ja": "人をイライラさせる",
        "cefr": "B2",
    },
    {
        "surface": "nerves",
        "headword": "nerve",
        "kind": "word",
        "part_of_speech": "noun",
        "meaning_ja": "神経",
        "cefr": "B1",
    },
]


def _items_schema(call: dict[str, Any]) -> dict[str, Any]:
    [tool] = call["tools"]
    return cast(dict[str, Any], tool["input_schema"]["properties"]["expressions"]["items"])


def test_asks_for_the_words_and_idioms_in_each_expression() -> None:
    fake = FakeAnthropic(tool_use_response({"expressions": SUGGESTED_EXPRESSIONS}))

    _suggest(fake)

    items = _items_schema(fake.calls[0])
    assert "vocabulary" in items["required"]
    # The example sentence's words are registered too, so the AI describes them as well.
    assert "例文" in items["properties"]["vocabulary"]["description"]
    assert "例文" in fake.calls[0]["system"].split("vocabulary")[1]
    vocab = items["properties"]["vocabulary"]["items"]
    assert vocab["properties"]["kind"]["enum"] == ["word", "idiom"]
    assert vocab["properties"]["cefr"]["enum"] == ["A1", "A2", "B1", "B2", "C1", "C2"]
    assert set(vocab["required"]) == {
        "surface",
        "headword",
        "kind",
        "part_of_speech",
        "meaning_ja",
        "cefr",
    }


def test_returns_the_vocabulary_of_each_expression() -> None:
    expressions = [{**SUGGESTED_EXPRESSIONS[0], "vocabulary": VOCABULARY}]
    fake = FakeAnthropic(tool_use_response({"expressions": expressions}))

    [expression] = _suggest(fake).expressions

    assert [v.model_dump() for v in expression.vocabulary] == VOCABULARY


def test_without_tags_the_tool_has_no_scene_field() -> None:
    fake = FakeAnthropic(tool_use_response({"expressions": SUGGESTED_EXPRESSIONS}))

    result = _suggest(fake)

    [tool] = fake.calls[0]["tools"]
    assert "scene_tags" not in tool["input_schema"]["properties"]
    assert result.scene_tags == []


def test_scene_tags_can_only_be_chosen_from_existing_tags() -> None:
    fake = FakeAnthropic(
        tool_use_response({"expressions": SUGGESTED_EXPRESSIONS, "scene_tags": ["日常"]})
    )

    result = suggest_expressions(
        cast(anthropic.Anthropic, fake), "疲れた", model="m", scene_tags=["日常", "旅行"]
    )

    [tool] = fake.calls[0]["tools"]
    schema = tool["input_schema"]
    assert schema["properties"]["scene_tags"]["items"]["enum"] == ["日常", "旅行"]
    assert "scene_tags" in schema["required"]
    assert "日常" in fake.calls[0]["system"]
    assert result.scene_tags == ["日常"]


def test_drops_scene_tags_that_are_not_existing_tags() -> None:
    fake = FakeAnthropic(
        tool_use_response({"expressions": SUGGESTED_EXPRESSIONS, "scene_tags": ["日常", "LINE"]})
    )

    result = suggest_expressions(
        cast(anthropic.Anthropic, fake), "疲れた", model="m", scene_tags=["日常"]
    )

    assert result.scene_tags == ["日常"]
