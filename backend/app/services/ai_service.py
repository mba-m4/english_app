import logging
from typing import Any

import anthropic
from fastapi import status
from pydantic import ValidationError

from app.core.errors import AppError
from app.schemas.ai import AiSuggestion, AiUsage

logger = logging.getLogger(__name__)

MAX_EXPRESSIONS = 5

TOOL_NAME = "propose_expressions"

PROPOSE_EXPRESSIONS_TOOL: dict[str, Any] = {
    "name": TOOL_NAME,
    "description": "日本語の口語フレーズに対して、ニュアンスの異なる英語表現を複数提案する",
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "expressions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "english_text": {"type": "string"},
                        "formality": {
                            "type": "string",
                            "enum": ["casual", "neutral", "formal", "slang"],
                        },
                        "nuance": {
                            "type": "string",
                            "description": "ニュアンスの違いと使用場面を日本語で説明",
                        },
                        "example_sentence": {"type": "string"},
                        "example_translation": {"type": "string"},
                    },
                    "required": [
                        "english_text",
                        "formality",
                        "nuance",
                        "example_sentence",
                        "example_translation",
                    ],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["expressions"],
        "additionalProperties": False,
    },
}

SYSTEM_PROMPT = f"""あなたは日本語の口語表現を自然な英語表現に変換する翻訳アシスタントです。
入力は教科書的ではない日常会話・感情表現であることが多いです。
以下を満たす2〜{MAX_EXPRESSIONS}個の英語表現を、
必ず {TOOL_NAME} ツールを呼び出して提案してください。
- フォーマル度が重複しないように選ぶ（casual/neutral/formal/slangから）
- ネイティブが実際に使う自然な言い回しであること
- 各表現のニュアンスの違いと使用場面を日本語で説明すること
- 例文と日本語訳を付けること"""


class AiProviderError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(status.HTTP_502_BAD_GATEWAY, "AI_PROVIDER_ERROR", message)


def suggest_expressions(
    client: anthropic.Anthropic, japanese_text: str, model: str
) -> AiSuggestion:
    # tool_choice stays "auto": forced tool use is rejected by newer models, so the
    # system prompt asks for the tool and strict mode keeps its input schema-valid.
    try:
        response = client.messages.create(
            model=model,
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            tools=[PROPOSE_EXPRESSIONS_TOOL],  # type: ignore[list-item]
            messages=[{"role": "user", "content": japanese_text}],
        )
    except anthropic.APIError as exc:
        logger.warning("AI suggest failed: %s", exc)
        raise AiProviderError("AIの呼び出しに失敗しました") from exc

    tool_input = next(
        (b.input for b in response.content if b.type == "tool_use" and b.name == TOOL_NAME),
        None,
    )
    expressions = tool_input.get("expressions") if isinstance(tool_input, dict) else None
    if not isinstance(expressions, list):
        raise AiProviderError("AIから表現候補を取得できませんでした")

    usage = AiUsage(
        input_tokens=response.usage.input_tokens, output_tokens=response.usage.output_tokens
    )
    logger.info(
        "AI suggest model=%s chars=%d input_tokens=%d output_tokens=%d",
        model,
        len(japanese_text),
        usage.input_tokens,
        usage.output_tokens,
    )

    try:
        return AiSuggestion(
            expressions=expressions[:MAX_EXPRESSIONS],
            model=model,
            usage=usage,
        )
    except ValidationError as exc:
        raise AiProviderError("AIの応答形式が不正です") from exc
