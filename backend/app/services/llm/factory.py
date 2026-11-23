"""Composition root for the AI: picks the adapter for the model chosen in settings."""

import logging
from typing import Protocol

import anthropic
from google import genai
from google.genai import types

from app.core.config import Settings
from app.services.llm.anthropic_llm import AnthropicLlm
from app.services.llm.base import AiProviderError, LlmClient
from app.services.llm.gemini_llm import GeminiLlm
from app.services.llm.mock_llm import MockLlm

logger = logging.getLogger(__name__)


class LlmFactory(Protocol):
    def for_model(self, model: str) -> LlmClient: ...


class ConfiguredLlmFactory:
    """Builds the client for a model from the API keys in the app config.

    In development a missing key falls back to the mock so the app works offline;
    anywhere else it is an error.
    """

    def __init__(self, config: Settings, keys: dict[str, str | None] | None = None) -> None:
        self._config = config
        # Keys entered on the settings screen win over the ones in .env.
        self._keys = keys or {}

    def _key(self, provider: str) -> str:
        return self._keys.get(provider) or getattr(self._config, f"{provider}_api_key")

    def for_model(self, model: str) -> LlmClient:
        timeout = self._config.ai_timeout_seconds
        if model.startswith("gemini-"):
            if not self._key("gemini"):
                return self._missing_key("GEMINI_API_KEY")
            client = genai.Client(
                api_key=self._key("gemini"),
                # The Gemini SDK takes the timeout in milliseconds.
                http_options=types.HttpOptions(timeout=int(timeout * 1000)),
            )
            return GeminiLlm(client)
        if not self._key("anthropic"):
            return self._missing_key("ANTHROPIC_API_KEY")
        return AnthropicLlm(anthropic.Anthropic(api_key=self._key("anthropic"), timeout=timeout))

    def _missing_key(self, name: str) -> LlmClient:
        if self._config.app_env == "development":
            logger.info("%s is not set: answering with the mock AI", name)
            return MockLlm()
        raise AiProviderError(f"{name} が設定されていません")
