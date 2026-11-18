"""Composition root for the AI: picks the adapter for the model chosen in settings."""

import logging
from typing import Protocol

import anthropic

from app.core.config import Settings
from app.services.llm.anthropic_llm import AnthropicLlm
from app.services.llm.base import AiProviderError, LlmClient
from app.services.llm.mock_llm import MockLlm

logger = logging.getLogger(__name__)


class LlmFactory(Protocol):
    def for_model(self, model: str) -> LlmClient: ...


class ConfiguredLlmFactory:
    """Builds the client for a model from the API keys in the app config.

    In development a missing key falls back to the mock so the app works offline;
    anywhere else it is an error.
    """

    def __init__(self, config: Settings) -> None:
        self._config = config

    def for_model(self, model: str) -> LlmClient:
        key = self._config.anthropic_api_key
        if not key:
            return self._missing_key("ANTHROPIC_API_KEY")
        return AnthropicLlm(
            anthropic.Anthropic(api_key=key, timeout=self._config.ai_timeout_seconds)
        )

    def _missing_key(self, name: str) -> LlmClient:
        if self._config.app_env == "development":
            logger.info("%s is not set: answering with the mock AI", name)
            return MockLlm()
        raise AiProviderError(f"{name} が設定されていません")
