import logging
from typing import Any

import anthropic

from app.schemas.ai import AiUsage
from app.services.llm.base import (
    CALL_FAILED,
    MAX_OUTPUT_TOKENS,
    NO_ANSWER,
    REFUSED,
    TRUNCATED,
    AiProviderError,
    StructuredRequest,
    StructuredResult,
)

logger = logging.getLogger(__name__)

# Haiku 4.5 rejects the effort parameter; the newer models think by default.
MODELS_WITHOUT_EFFORT = {"claude-haiku-4-5"}


class AnthropicLlm:
    """Answers through a strict tool whose input schema is the requested JSON schema."""

    def __init__(self, client: anthropic.Anthropic) -> None:
        self._client = client

    def generate(self, request: StructuredRequest) -> StructuredResult:
        tool = {
            "name": request.name,
            "description": request.description,
            "strict": True,
            "input_schema": request.schema,
        }
        # tool_choice stays "auto": forced tool use is rejected by newer models, so the
        # system prompt asks for the tool and strict mode keeps its input schema-valid.
        system = f"{request.system}\n必ず {request.name} ツールを呼び出して答えてください。"
        # The tasks are simple: low effort keeps them quick and cheap.
        options: dict[str, Any] = (
            {} if request.model in MODELS_WITHOUT_EFFORT else {"output_config": {"effort": "low"}}
        )
        try:
            response = self._client.messages.create(
                model=request.model,
                max_tokens=MAX_OUTPUT_TOKENS,
                system=system,
                tools=[tool],  # type: ignore[list-item]
                messages=[{"role": "user", "content": request.text}],
                **options,
            )
        except anthropic.APIError as exc:
            logger.warning("Anthropic %s failed: %s", request.name, exc)
            raise AiProviderError(CALL_FAILED) from exc

        tool_input = next(
            (b.input for b in response.content if b.type == "tool_use" and b.name == request.name),
            None,
        )
        if not isinstance(tool_input, dict):
            stop_reason = getattr(response, "stop_reason", None)
            logger.warning(
                "Anthropic %s gave no tool call (stop_reason=%s)", request.name, stop_reason
            )
            if stop_reason == "refusal":
                raise AiProviderError(REFUSED)
            if stop_reason == "max_tokens":
                raise AiProviderError(TRUNCATED)
            raise AiProviderError(NO_ANSWER)
        usage = AiUsage(
            input_tokens=response.usage.input_tokens, output_tokens=response.usage.output_tokens
        )
        return StructuredResult(data=tool_input, usage=usage)
