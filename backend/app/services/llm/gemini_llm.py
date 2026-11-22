import json
import logging
from typing import Any

from google import genai
from google.genai import errors, types

from app.schemas.ai import AiUsage
from app.services.llm.base import (
    CALL_FAILED,
    MAX_OUTPUT_TOKENS,
    NO_ANSWER,
    REFUSED,
    TRUNCATED,
    AiProviderError,
    ChatReply,
    ChatRequest,
    StructuredRequest,
    StructuredResult,
)

logger = logging.getLogger(__name__)

# Finish reasons meaning the model or its filters declined to answer.
_DECLINED = {
    types.FinishReason.SAFETY,
    types.FinishReason.PROHIBITED_CONTENT,
    types.FinishReason.BLOCKLIST,
    types.FinishReason.SPII,
    types.FinishReason.RECITATION,
}


class GeminiLlm:
    """Answers with Gemini's JSON mode, constrained by the requested JSON schema."""

    def __init__(self, client: genai.Client) -> None:
        self._client = client

    def generate(self, request: StructuredRequest) -> StructuredResult:
        config = types.GenerateContentConfig(
            system_instruction=request.system,
            response_mime_type="application/json",
            response_json_schema=request.schema,
            max_output_tokens=MAX_OUTPUT_TOKENS,
        )
        try:
            response = self._client.models.generate_content(
                model=request.model, contents=request.text, config=config
            )
        except errors.APIError as exc:
            logger.warning("Gemini %s failed: %s", request.name, exc)
            raise AiProviderError(CALL_FAILED) from exc

        data = _parse(response.text)
        if data is None:
            finish = response.candidates[0].finish_reason if response.candidates else None
            blocked = response.prompt_feedback and response.prompt_feedback.block_reason
            logger.warning(
                "Gemini %s gave no JSON (finish_reason=%s, block_reason=%s)",
                request.name,
                finish,
                blocked,
            )
            if blocked or finish in _DECLINED:
                raise AiProviderError(REFUSED)
            if finish == types.FinishReason.MAX_TOKENS:
                raise AiProviderError(TRUNCATED)
            raise AiProviderError(NO_ANSWER)
        meta = response.usage_metadata
        usage = AiUsage(
            input_tokens=(meta and meta.prompt_token_count) or 0,
            # Thinking is billed as output, as it is on Claude.
            output_tokens=((meta and meta.candidates_token_count) or 0)
            + ((meta and meta.thoughts_token_count) or 0),
        )
        return StructuredResult(data=data, usage=usage)

    def chat(self, request: ChatRequest) -> ChatReply:
        raise AiProviderError(
            "Geminiのモデルはまだ会話に対応していません。設定でClaudeのモデルを選んでください"
        )


def _parse(text: str | None) -> dict[str, Any] | None:
    if not text:
        return None
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None
