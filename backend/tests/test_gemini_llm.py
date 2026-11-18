import json
from types import SimpleNamespace
from typing import Any, cast

import pytest
from google import genai
from google.genai import errors, types

from app.core.config import Settings
from app.services.llm.base import AiProviderError, StructuredRequest
from app.services.llm.factory import ConfiguredLlmFactory
from app.services.llm.gemini_llm import GeminiLlm
from app.services.llm.mock_llm import MockLlm

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"headword": {"type": "string"}},
    "required": ["headword"],
    "additionalProperties": False,
}
REQUEST = StructuredRequest(
    name="describe_word",
    description="単語を説明する",
    system="あなたは辞書です。",
    schema=SCHEMA,
    text="予約",
    model="gemini-3.1-flash-lite",
)


def _response(
    text: str | None = '{"headword": "reservation"}',
    finish_reason: types.FinishReason = types.FinishReason.STOP,
    block_reason: str | None = None,
) -> Any:
    return SimpleNamespace(
        text=text,
        candidates=[SimpleNamespace(finish_reason=finish_reason)] if not block_reason else [],
        prompt_feedback=SimpleNamespace(block_reason=block_reason) if block_reason else None,
        usage_metadata=SimpleNamespace(
            prompt_token_count=120, candidates_token_count=30, thoughts_token_count=50
        ),
    )


class FakeGenai:
    """Stands in for genai.Client: records generate_content() kwargs, returns or raises."""

    def __init__(self, result: Any) -> None:
        self.calls: list[dict[str, Any]] = []
        self._result = result
        self.models = SimpleNamespace(generate_content=self._generate)

    def _generate(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


def _llm(fake: FakeGenai) -> GeminiLlm:
    return GeminiLlm(cast(genai.Client, fake))


def test_asks_for_json_matching_the_schema() -> None:
    fake = FakeGenai(_response())

    _llm(fake).generate(REQUEST)

    [call] = fake.calls
    assert call["model"] == "gemini-3.1-flash-lite"
    assert call["contents"] == "予約"
    config = call["config"]
    assert config.system_instruction == "あなたは辞書です。"
    assert config.response_mime_type == "application/json"
    assert config.response_json_schema == SCHEMA
    assert config.max_output_tokens >= 16000


def test_returns_the_parsed_json_and_counts_thinking_as_output() -> None:
    result = _llm(FakeGenai(_response())).generate(REQUEST)

    assert result.data == {"headword": "reservation"}
    assert (result.usage.input_tokens, result.usage.output_tokens) == (120, 80)


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (_response(None, types.FinishReason.SAFETY), "AIが回答を控えました"),
        (_response(None, types.FinishReason.PROHIBITED_CONTENT), "AIが回答を控えました"),
        (_response(None, block_reason="SAFETY"), "AIが回答を控えました"),
        (_response('{"headword": "res', types.FinishReason.MAX_TOKENS), "途中で切れました"),
        (_response("not json"), "AIから回答を取得できませんでした"),
        (_response("[1, 2]"), "AIから回答を取得できませんでした"),
        (_response(None), "AIから回答を取得できませんでした"),
    ],
    ids=["safety", "prohibited", "prompt-blocked", "max-tokens", "not-json", "not-object", "empty"],
)
def test_explains_why_there_is_no_usable_answer(response: Any, message: str) -> None:
    with pytest.raises(AiProviderError) as exc_info:
        _llm(FakeGenai(response)).generate(REQUEST)

    assert message in exc_info.value.message


def test_api_failure_is_a_provider_error() -> None:
    fake = FakeGenai(errors.APIError(429, {"error": {"message": "quota"}}))

    with pytest.raises(AiProviderError) as exc_info:
        _llm(fake).generate(REQUEST)

    assert "AIの呼び出しに失敗しました" in exc_info.value.message


def test_reads_json_written_with_unicode_escapes() -> None:
    text = json.dumps({"headword": "予約"})  # ensure_ascii escapes the kanji

    assert _llm(FakeGenai(_response(text))).generate(REQUEST).data == {"headword": "予約"}


def _config(**values: Any) -> Settings:
    return Settings(_env_file=None, **values)  # type: ignore[call-arg]


def test_factory_sends_gemini_models_to_gemini() -> None:
    factory = ConfiguredLlmFactory(_config(gemini_api_key="g-test"))

    assert isinstance(factory.for_model("gemini-3.1-flash-lite"), GeminiLlm)


def test_factory_without_a_gemini_key_uses_the_mock_only_in_development() -> None:
    dev = ConfiguredLlmFactory(_config(gemini_api_key="", app_env="development"))
    prod = ConfiguredLlmFactory(_config(gemini_api_key="", app_env="production"))

    assert isinstance(dev.for_model("gemini-3.1-flash-lite"), MockLlm)
    with pytest.raises(AiProviderError) as exc_info:
        prod.for_model("gemini-3.1-flash-lite")
    assert "GEMINI_API_KEY" in exc_info.value.message


def test_an_anthropic_key_alone_does_not_answer_gemini_models() -> None:
    factory = ConfiguredLlmFactory(
        _config(anthropic_api_key="sk-test", gemini_api_key="", app_env="production")
    )

    with pytest.raises(AiProviderError):
        factory.for_model("gemini-3.1-flash-lite")
