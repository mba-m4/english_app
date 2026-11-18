"""The AI features only talk to the LlmClient port, never to a provider SDK."""

from typing import Any

import pytest

from app.core.config import Settings
from app.schemas.ai import AiUsage
from app.services.ai_service import describe_word, suggest_expressions
from app.services.llm.anthropic_llm import AnthropicLlm
from app.services.llm.base import AiProviderError, StructuredRequest, StructuredResult
from app.services.llm.factory import ConfiguredLlmFactory
from app.services.llm.mock_llm import MockLlm
from tests.fakes import SUGGESTED_EXPRESSIONS
from tests.test_ai_word import RESERVATION


class RecordingLlm:
    def __init__(self, data: dict[str, Any]) -> None:
        self.data = data
        self.requests: list[StructuredRequest] = []

    def generate(self, request: StructuredRequest) -> StructuredResult:
        self.requests.append(request)
        return StructuredResult(self.data, AiUsage(input_tokens=3, output_tokens=4))


def test_suggest_sends_a_provider_neutral_json_request() -> None:
    llm = RecordingLlm({"expressions": SUGGESTED_EXPRESSIONS})

    result = suggest_expressions(llm, "疲れた", model="any-model", scene_tags=["日常"])

    [request] = llm.requests
    assert (request.name, request.text, request.model) == (
        "propose_expressions",
        "疲れた",
        "any-model",
    )
    assert request.schema["properties"]["scene_tags"]["items"]["enum"] == ["日常"]
    # How to deliver the JSON (a tool, a response schema…) is the adapter's business.
    assert "ツール" not in request.system
    assert result.usage == AiUsage(input_tokens=3, output_tokens=4)


def test_describe_word_sends_a_provider_neutral_json_request() -> None:
    llm = RecordingLlm(RESERVATION)

    word = describe_word(llm, "予約", model="any-model")

    [request] = llm.requests
    assert request.name == "describe_word"
    assert set(request.schema["required"]) >= {"headword", "meanings", "examples"}
    assert "ツール" not in request.system
    assert word.headword == "reservation"


def _config(**values: Any) -> Settings:
    return Settings(_env_file=None, **values)  # type: ignore[call-arg]


def test_factory_uses_anthropic_when_its_key_is_set() -> None:
    factory = ConfiguredLlmFactory(_config(anthropic_api_key="sk-test"))

    assert isinstance(factory.for_model("claude-haiku-5-5"), AnthropicLlm)


def test_factory_falls_back_to_the_mock_in_development_without_a_key() -> None:
    factory = ConfiguredLlmFactory(_config(anthropic_api_key="", app_env="development"))

    assert isinstance(factory.for_model("claude-haiku-5-5"), MockLlm)


def test_factory_refuses_to_run_without_a_key_outside_development() -> None:
    factory = ConfiguredLlmFactory(_config(anthropic_api_key="", app_env="production"))

    with pytest.raises(AiProviderError) as exc_info:
        factory.for_model("claude-haiku-5-5")

    assert "ANTHROPIC_API_KEY" in exc_info.value.message
