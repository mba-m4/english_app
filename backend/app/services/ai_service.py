import copy
import logging
from typing import Any

import anthropic
from fastapi import status
from pydantic import ValidationError

from app.core.errors import AppError
from app.models.vocab import CEFR_LEVELS, VOCAB_KINDS
from app.schemas.ai import AiSuggestion, AiUsage, WordDescription

logger = logging.getLogger(__name__)

MAX_EXPRESSIONS = 5
# Room for the newer models' thinking as well as a long tool call; non-streaming
# requests stay well under the SDK's timeout at this size.
MAX_TOKENS = 16000
# Haiku 4.5 rejects the effort parameter; the newer models think by default.
MODELS_WITHOUT_EFFORT = {"claude-haiku-4-5"}

TOOL_NAME = "propose_expressions"

PROPOSE_EXPRESSIONS_TOOL: dict[str, Any] = {
    "name": TOOL_NAME,
    "description": "日本語の口語フレーズに対して、ニュアンスの異なる英語表現を複数提案する",
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "japanese_text": {
                "type": "string",
                "description": "入力の自然な日本語。入力が日本語ならそのまま、英語なら日本語訳",
            },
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
                        "vocabulary": {
                            "type": "array",
                            "description": "この表現と例文に含まれるすべての単語と熟語・句動詞",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "surface": {
                                        "type": "string",
                                        "description": "表現の中での書かれ方",
                                    },
                                    "headword": {
                                        "type": "string",
                                        "description": "辞書の見出し語（原形）",
                                    },
                                    "kind": {"type": "string", "enum": list(VOCAB_KINDS)},
                                    "part_of_speech": {"type": "string"},
                                    "meaning_ja": {
                                        "type": "string",
                                        "description": "この表現の中での意味を日本語で",
                                    },
                                    "cefr": {"type": "string", "enum": list(CEFR_LEVELS)},
                                },
                                "required": [
                                    "surface",
                                    "headword",
                                    "kind",
                                    "part_of_speech",
                                    "meaning_ja",
                                    "cefr",
                                ],
                                "additionalProperties": False,
                            },
                        },
                    },
                    "required": [
                        "english_text",
                        "formality",
                        "nuance",
                        "example_sentence",
                        "example_translation",
                        "vocabulary",
                    ],
                    "additionalProperties": False,
                },
            },
        },
        "required": ["japanese_text", "expressions"],
        "additionalProperties": False,
    },
}

SYSTEM_PROMPT = f"""あなたは日本語の口語表現を自然な英語表現に変換する翻訳アシスタントです。
入力は日本語か英語で、教科書的ではない日常会話・感情表現であることが多いです。
入力が英語のときは、その意味の自然な日本語を japanese_text に入れ、
入力の英語（不自然なら自然に直したもの）を表現の1つに含めてください。
以下を満たす2〜{MAX_EXPRESSIONS}個の英語表現を、
必ず {TOOL_NAME} ツールを呼び出して提案してください。
- フォーマル度が重複しないように選ぶ（casual/neutral/formal/slangから）
- ネイティブが実際に使う自然な言い回しであること
- 各表現のニュアンスの違いと使用場面を日本語で説明すること
- 例文と日本語訳を付けること
- 各表現の vocabulary に、表現と例文に含まれるすべての単語（冠詞・代名詞も含む）と
  熟語・句動詞を挙げ、見出し語（原形。分詞形容詞は tired のようにそのまま）・品詞・
  その表現での意味・CEFRレベルを付けること"""

SCENE_PROMPT = """
- scene_tags に、このフレーズを使う場面として当てはまるタグを次の中から1〜2個選ぶこと: {names}"""


SOURCE_PROMPTS = {
    "ja": "\n- 入力は日本語です（ローマ字で書かれていても日本語として扱う）",
    "en": "\n- 入力は英語です（日本語の固有名詞が混ざっていても英語の文として扱う）",
}


def _tool_and_prompt(
    scene_tags: list[str], source_lang: str | None = None
) -> tuple[dict[str, Any], str]:
    prompt = SYSTEM_PROMPT + (SOURCE_PROMPTS[source_lang] if source_lang else "")
    if not scene_tags:
        return PROPOSE_EXPRESSIONS_TOOL, prompt
    tool = copy.deepcopy(PROPOSE_EXPRESSIONS_TOOL)
    schema = tool["input_schema"]
    # The enum keeps the AI to existing tags instead of inventing new ones.
    schema["properties"]["scene_tags"] = {
        "type": "array",
        "items": {"type": "string", "enum": scene_tags},
    }
    schema["required"] = [*schema["required"], "scene_tags"]
    return tool, prompt + SCENE_PROMPT.format(names="、".join(scene_tags))


class AiProviderError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(status.HTTP_502_BAD_GATEWAY, "AI_PROVIDER_ERROR", message)


def _call_tool(
    client: anthropic.Anthropic, model: str, system: str, tool: dict[str, Any], text: str
) -> tuple[dict[str, Any], AiUsage]:
    """Ask the model to answer through `tool`; return the tool input and token usage."""
    # tool_choice stays "auto": forced tool use is rejected by newer models, so the
    # system prompt asks for the tool and strict mode keeps its input schema-valid.
    # Translating is simple work: low effort keeps it quick and cheap.
    options: dict[str, Any] = (
        {} if model in MODELS_WITHOUT_EFFORT else {"output_config": {"effort": "low"}}
    )
    try:
        response = client.messages.create(
            model=model,
            max_tokens=MAX_TOKENS,
            system=system,
            tools=[tool],  # type: ignore[list-item]
            messages=[{"role": "user", "content": text}],
            **options,
        )
    except anthropic.APIError as exc:
        logger.warning("AI %s failed: %s", tool["name"], exc)
        raise AiProviderError("AIの呼び出しに失敗しました") from exc

    tool_input = next(
        (b.input for b in response.content if b.type == "tool_use" and b.name == tool["name"]),
        None,
    )
    if not isinstance(tool_input, dict):
        stop_reason = getattr(response, "stop_reason", None)
        logger.warning("AI %s gave no tool call (stop_reason=%s)", tool["name"], stop_reason)
        if stop_reason == "refusal":
            raise AiProviderError("AIが回答を控えました。言い回しを変えて試してください")
        if stop_reason == "max_tokens":
            raise AiProviderError("AIの回答が長すぎて途中で切れました。短い文で試してください")
        raise AiProviderError("AIから回答を取得できませんでした")
    usage = AiUsage(
        input_tokens=response.usage.input_tokens, output_tokens=response.usage.output_tokens
    )
    logger.info(
        "AI %s model=%s chars=%d input_tokens=%d output_tokens=%d",
        tool["name"],
        model,
        len(text),
        usage.input_tokens,
        usage.output_tokens,
    )
    return tool_input, usage


def suggest_expressions(
    client: anthropic.Anthropic,
    japanese_text: str,
    model: str,
    scene_tags: list[str] | None = None,
    source_lang: str | None = None,
) -> AiSuggestion:
    tool, system = _tool_and_prompt(scene_tags or [], source_lang)
    tool_input, usage = _call_tool(client, model, system, tool, japanese_text)
    expressions = tool_input.get("expressions")
    if not isinstance(expressions, list):
        raise AiProviderError("AIから表現候補を取得できませんでした")

    chosen = tool_input.get("scene_tags")
    translation = tool_input.get("japanese_text")
    known = set(scene_tags or [])
    picked = [t for t in chosen if t in known] if isinstance(chosen, list) else []

    try:
        return AiSuggestion(
            expressions=expressions[:MAX_EXPRESSIONS],
            model=model,
            usage=usage,
            scene_tags=picked,
            japanese_text=translation if isinstance(translation, str) and translation else None,
        )
    except ValidationError as exc:
        raise AiProviderError("AIの応答形式が不正です") from exc


WORD_TOOL_NAME = "describe_word"

DESCRIBE_WORD_TOOL: dict[str, Any] = {
    "name": WORD_TOOL_NAME,
    "description": "英単語・熟語（または日本語の単語に当たる英語）を辞書のように説明する",
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "headword": {"type": "string", "description": "英語の見出し語（原形）"},
            "kind": {"type": "string", "enum": list(VOCAB_KINDS)},
            "cefr": {"type": "string", "enum": list(CEFR_LEVELS)},
            "japanese_text": {"type": "string", "description": "代表的な日本語の意味（短く）"},
            "meanings": {
                "type": "array",
                "description": "よく使われる意味（1〜3個、よく使う順）",
                "items": {
                    "type": "object",
                    "properties": {
                        "part_of_speech": {"type": "string"},
                        "meaning_ja": {"type": "string"},
                    },
                    "required": ["part_of_speech", "meaning_ja"],
                    "additionalProperties": False,
                },
            },
            "explanation": {
                "type": "string",
                "description": "使い方・ニュアンス・似た語との違いを日本語で2〜3文",
            },
            "examples": {
                "type": "array",
                "description": "この語を使った日常会話の自然なフレーズ3個",
                "items": {
                    "type": "object",
                    "properties": {
                        "english_sentence": {"type": "string"},
                        "japanese_translation": {"type": "string"},
                    },
                    "required": ["english_sentence", "japanese_translation"],
                    "additionalProperties": False,
                },
            },
            "vocabulary": PROPOSE_EXPRESSIONS_TOOL["input_schema"]["properties"]["expressions"][
                "items"
            ]["properties"]["vocabulary"],
        },
        "required": [
            "headword",
            "kind",
            "cefr",
            "japanese_text",
            "meanings",
            "explanation",
            "examples",
            "vocabulary",
        ],
        "additionalProperties": False,
    },
}

WORD_SYSTEM_PROMPT = f"""あなたは日本人の英語学習者のための英英・英和辞書です。
入力は英単語・熟語、またはそれに当たる日本語の単語です。
必ず {WORD_TOOL_NAME} ツールで答えてください。
- 入力が日本語なら、日常会話で最も自然に使う英語を見出し語にする
- 例文は教科書的でない、ネイティブが日常で実際に言う短いフレーズにする
- vocabulary に、例文に含まれるすべての単語（冠詞・代名詞も含む）と熟語・句動詞を挙げ、
  見出し語（原形。分詞形容詞はそのまま）・品詞・その文での意味・CEFRレベルを付けること"""


def describe_word(client: anthropic.Anthropic, text: str, model: str) -> WordDescription:
    tool_input, usage = _call_tool(client, model, WORD_SYSTEM_PROMPT, DESCRIBE_WORD_TOOL, text)
    try:
        return WordDescription(**tool_input, model=model, usage=usage)
    except (ValidationError, TypeError) as exc:
        raise AiProviderError("AIの応答形式が不正です") from exc
