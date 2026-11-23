"""The AI features: translating a phrase and describing a word.

Each feature is a prompt plus a JSON schema sent through an `LlmClient`; which
provider answers is decided by whoever builds the client (see `app.services.llm`).
"""

import copy
import logging
from typing import Any

from pydantic import ValidationError

from app.models.vocab import CEFR_LEVELS, VOCAB_KINDS
from app.schemas.ai import AiSuggestion, WordDescription
from app.services.llm.base import AiProviderError, LlmClient, StructuredRequest, StructuredResult
from app.services.parts_of_speech import PARTS_OF_SPEECH

__all__ = ["AiProviderError", "describe_word", "suggest_expressions"]

logger = logging.getLogger(__name__)

MAX_EXPRESSIONS = 5

TASK_NAME = "propose_expressions"
TASK_DESCRIPTION = "日本語の口語フレーズに対して、ニュアンスの異なる英語表現を複数提案する"

EXPRESSIONS_SCHEMA: dict[str, Any] = {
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
                    "english_text": {
                        "type": "string",
                        "description": "入力全体の英訳（入力が複数の文ならすべての文を含める）",
                    },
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
                                "part_of_speech": {
                                    "type": "string",
                                    "enum": list(PARTS_OF_SPEECH),
                                    "description": "その語に実際にある品詞",
                                },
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
}

SYSTEM_PROMPT = f"""あなたは日本語の口語表現を自然な英語表現に変換する翻訳アシスタントです。
入力は日本語か英語で、教科書的ではない日常会話・感情表現であることが多いです。
入力が英語のときは、その意味の自然な日本語を japanese_text に入れ、
入力の英語（不自然なら自然に直したもの）を表現の1つに含めてください。
以下を満たす2〜{MAX_EXPRESSIONS}個の英語表現を提案してください。
- どの表現も入力全体を訳すこと。入力が複数の文なら、すべての文を訳した英文にする
  （一部の文だけ・要約だけにしない）。入力が長いときは表現を2〜3個にしてよい
- 1つ目は入力に最も忠実で自然な訳にする（翻訳結果として大きく表示される）。
  2つ目以降で言い回しやフォーマル度を変える
- フォーマル度が重複しないように選ぶ（casual/neutral/formal/slangから）
- ネイティブが実際に使う自然な言い回しであること
- 各表現のニュアンスの違いと使用場面を日本語で説明すること
- 例文と日本語訳を付けること
- 各表現の vocabulary に、表現と例文に含まれるすべての単語（冠詞・代名詞も含む）と
  熟語・句動詞を挙げ、見出し語（原形。分詞形容詞は tired のようにそのまま）・品詞・
  その表現での意味・CEFRレベルを付けること。品詞は一覧の日本語から、その語に
  実際にある品詞を選ぶ（annoying に「名詞」を付けるような辞書にない品詞にしない）"""

SCENE_PROMPT = """
- scene_tags に、このフレーズを使う場面として当てはまるタグを次の中から1〜2個選ぶこと: {names}"""


SOURCE_PROMPTS = {
    "ja": "\n- 入力は日本語です（ローマ字で書かれていても日本語として扱う）",
    "en": "\n- 入力は英語です（日本語の固有名詞が混ざっていても英語の文として扱う）",
}


def _schema_and_prompt(
    scene_tags: list[str], source_lang: str | None = None
) -> tuple[dict[str, Any], str]:
    prompt = SYSTEM_PROMPT + (SOURCE_PROMPTS[source_lang] if source_lang else "")
    if not scene_tags:
        return EXPRESSIONS_SCHEMA, prompt
    schema = copy.deepcopy(EXPRESSIONS_SCHEMA)
    # The enum keeps the AI to existing tags instead of inventing new ones.
    schema["properties"]["scene_tags"] = {
        "type": "array",
        "items": {"type": "string", "enum": scene_tags},
    }
    schema["required"] = [*schema["required"], "scene_tags"]
    return schema, prompt + SCENE_PROMPT.format(names="、".join(scene_tags))


def _ask(llm: LlmClient, request: StructuredRequest) -> StructuredResult:
    result = llm.generate(request)
    logger.info(
        "AI %s model=%s chars=%d input_tokens=%d output_tokens=%d",
        request.name,
        request.model,
        len(request.text),
        result.usage.input_tokens,
        result.usage.output_tokens,
    )
    return result


def suggest_expressions(
    llm: LlmClient,
    text: str,
    model: str,
    scene_tags: list[str] | None = None,
    source_lang: str | None = None,
) -> AiSuggestion:
    schema, system = _schema_and_prompt(scene_tags or [], source_lang)
    request = StructuredRequest(TASK_NAME, TASK_DESCRIPTION, system, schema, text, model)
    result = _ask(llm, request)
    tool_input, usage = result.data, result.usage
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


WORD_TASK_NAME = "describe_word"
WORD_TASK_DESCRIPTION = "英単語・熟語（または日本語の単語に当たる英語）を辞書のように説明する"

WORD_SCHEMA: dict[str, Any] = {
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
                    "part_of_speech": {
                        "type": "string",
                        "enum": list(PARTS_OF_SPEECH),
                        "description": "その語に実際にある品詞（辞書にない品詞にしない）",
                    },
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
        "vocabulary": EXPRESSIONS_SCHEMA["properties"]["expressions"]["items"]["properties"][
            "vocabulary"
        ],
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
}

WORD_SYSTEM_PROMPT = """あなたは日本人の英語学習者のための英英・英和辞書です。
入力は英単語・熟語、またはそれに当たる日本語の単語です。
- 入力が日本語なら、日常会話で最も自然に使う英語を見出し語にする
- 例文は教科書的でない、ネイティブが日常で実際に言う短いフレーズにする
- vocabulary に、例文に含まれるすべての単語（冠詞・代名詞も含む）と熟語・句動詞を挙げ、
  見出し語（原形。分詞形容詞はそのまま）・品詞・その文での意味・CEFRレベルを付けること
- 品詞は一覧の日本語から、その語に実際にある品詞だけを選ぶ（辞書にない品詞を作らない）"""


def describe_word(llm: LlmClient, text: str, model: str) -> WordDescription:
    request = StructuredRequest(
        WORD_TASK_NAME, WORD_TASK_DESCRIPTION, WORD_SYSTEM_PROMPT, WORD_SCHEMA, text, model
    )
    result = _ask(llm, request)
    try:
        return WordDescription(**result.data, model=model, usage=result.usage)
    except (ValidationError, TypeError) as exc:
        raise AiProviderError("AIの応答形式が不正です") from exc
