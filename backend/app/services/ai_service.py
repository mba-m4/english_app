"""The AI features: translating a phrase, describing a word, explaining a quiz answer.

Each feature is a prompt plus a JSON schema sent through an `LlmClient`; which
provider answers is decided by whoever builds the client (see `app.services.llm`).
"""

import copy
import logging
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from app.models.vocab import CEFR_LEVELS, VOCAB_KINDS
from app.schemas.ai import AiSuggestion, AnswerExplanation, WordDescription
from app.services.llm.base import AiProviderError, LlmClient, StructuredRequest, StructuredResult
from app.services.parts_of_speech import PARTS_OF_SPEECH

__all__ = [
    "AiProviderError",
    "QuizQuestion",
    "describe_word",
    "explain_answer",
    "suggest_expressions",
    "list_confusables",
    "transcribe_words",
]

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


EXPLAIN_TASK_NAME = "explain_answer"
EXPLAIN_TASK_DESCRIPTION = "英単語クイズの1問を、英語教師として日本語で解説する"

_TEXT = {"type": "string"}
EXPLAIN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "point": {
            "type": "string",
            "description": "この問題のポイントを1〜2文で（なぜその答えになるか）",
        },
        "grammar": {
            "type": "string",
            "description": (
                "例文がある問題なら、文の構造から答えが決まる理由（入るのは副詞でなく形容詞、"
                "後ろが動名詞だから、など）。例文がなければ空文字"
            ),
        },
        "why_not": {
            "type": "array",
            "description": "正解以外の各選択肢について、その意味と、なぜ当てはまらないか",
            "items": {
                "type": "object",
                "properties": {"choice": _TEXT, "reason": _TEXT},
                "required": ["choice", "reason"],
                "additionalProperties": False,
            },
        },
        "word_notes": {
            "type": "string",
            "description": "正解の語の知識：コアイメージ、よく一緒に使う語、語法、使う場面",
        },
        "related": {
            "type": "array",
            "description": "似た語・別の言い方・反対の意味の語（2〜4個）と、正解との違い",
            "items": {
                "type": "object",
                "properties": {"expression": _TEXT, "note": _TEXT},
                "required": ["expression", "note"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["point", "grammar", "why_not", "word_notes", "related"],
    "additionalProperties": False,
}

EXPLAIN_SYSTEM_PROMPT = """あなたは日本人の大人の英語学習者を教える、経験豊富な英語教師です。
学習者が単語クイズに答えました。TOEICの解説のように、なぜその答えになるのかを教えてください。
- すべて日本語で、簡潔に。英語の語句や例はそのまま英語で書いてよい
- 品詞・語法・コロケーション・文の構造など、次に似た問題で迷わないための考え方を示す
- 学習者が間違えた場合は、選んだ答えがなぜ違うのかを特に丁寧に説明する
- 辞書にない意味や用法を作らない"""

_QUIZ_TYPE_NAMES = {
    "ja_to_en": "日本語の意味から英語を選ぶ",
    "en_to_ja": "英語から日本語の意味を選ぶ",
    "ja_to_en_input": "日本語の意味から英語を書く",
    "flashcard": "単語カード（自己採点）",
    "cloze": "例文の空欄に入る語を選ぶ",
    "speaking": "日本語の意味から英語を言う",
}


@dataclass(frozen=True)
class QuizQuestion:
    """One question as the learner saw and answered it."""

    quiz_type: str
    prompt: str
    # The Japanese of the sentence, or the sentence shown under the prompt.
    hint: str | None
    choices: list[str]
    answer: str
    # What the learner picked, typed or said; None when they gave up.
    selected: str | None
    correct: bool
    headword: str
    meanings: list[str]
    cefr: str | None


def _question_text(q: QuizQuestion) -> str:
    if q.selected is None:
        learner = "答えなかった"
    else:
        learner = f"{q.selected}（{'正解' if q.correct else '不正解'}）"
    lines = [
        f"問題形式: {_QUIZ_TYPE_NAMES.get(q.quiz_type, q.quiz_type)}",
        f"問題: {q.prompt}",
        *([f"補足: {q.hint}"] if q.hint else []),
        *([f"選択肢: {' / '.join(q.choices)}"] if q.choices else []),
        f"正解: {q.answer}",
        f"学習者の答え: {learner}",
        f"出題した語: {q.headword}（CEFR {q.cefr or '不明'}）",
        *[f"- {m}" for m in q.meanings],
    ]
    return "\n".join(lines)


def explain_answer(llm: LlmClient, question: QuizQuestion, model: str) -> AnswerExplanation:
    request = StructuredRequest(
        EXPLAIN_TASK_NAME,
        EXPLAIN_TASK_DESCRIPTION,
        EXPLAIN_SYSTEM_PROMPT,
        EXPLAIN_SCHEMA,
        _question_text(question),
        model,
    )
    result = _ask(llm, request)
    try:
        return AnswerExplanation(**result.data)
    except (ValidationError, TypeError) as exc:
        raise AiProviderError("AIの応答形式が不正です") from exc


IPA_TASK_NAME = "transcribe_words"
IPA_TASK_DESCRIPTION = "英単語・熟語の発音をIPAで書く"
IPA_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "words": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "headword": {"type": "string", "description": "入力のとおりの見出し語"},
                    "ipa": {
                        "type": "string",
                        "description": "米音のIPA（スラッシュなし、強勢記号つき）",
                    },
                },
                "required": ["headword", "ipa"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["words"],
    "additionalProperties": False,
}
IPA_SYSTEM_PROMPT = """あなたは英語の発音辞書です。1行に1つずつ渡される英単語・熟語すべてについて、
辞書に載っている標準的なアメリカ英語の発音をIPAで書いてください。
- 熟語は語ごとにスペースで区切り、文中で普通に言うときの発音にする
- 「~」「A」「B」「someone」などの記号やプレースホルダーはそのまま残す
- 見出し語は入力のとおりに返す"""


def transcribe_words(llm: LlmClient, headwords: list[str], model: str) -> dict[str, str]:
    """Headword → IPA without slashes, for the words the AI answered."""
    request = StructuredRequest(
        IPA_TASK_NAME,
        IPA_TASK_DESCRIPTION,
        IPA_SYSTEM_PROMPT,
        IPA_SCHEMA,
        "\n".join(headwords),
        model,
    )
    result = _ask(llm, request)
    try:
        words = result.data["words"]
        return {w["headword"]: w["ipa"].strip().strip("/[]").strip() for w in words}
    except (KeyError, TypeError, AttributeError) as exc:
        raise AiProviderError("AIの応答形式が不正です") from exc


CONFUSABLES_TASK_NAME = "list_confusables"
CONFUSABLES_TASK_DESCRIPTION = "英単語クイズの誤答選択肢になる、紛らわしい語を挙げる"
CONFUSABLES_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "words": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "headword": {"type": "string", "description": "入力のとおりの見出し語"},
                    "confusables": {
                        "type": "array",
                        "description": "紛らわしいが正解にはならない語（3個）",
                        "items": {
                            "type": "object",
                            "properties": {
                                "word": {"type": "string"},
                                "meaning_ja": {
                                    "type": "string",
                                    "description": "その語の代表的な日本語の意味（短く）",
                                },
                            },
                            "required": ["word", "meaning_ja"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["headword", "confusables"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["words"],
    "additionalProperties": False,
}
CONFUSABLES_SYSTEM_PROMPT = """あなたはTOEICの問題作成者です。
1行に1つずつ「見出し語: 意味」が渡されます。
それぞれについて、4択問題の誤答選択肢にする紛らわしい英語を3個挙げてください。
- 優先順: 同じ語根で品詞が違う語（happy / happily / happiness）、綴りや発音が似た語
  （affect / effect）、意味を取り違えやすい語（borrow / lend）
- 熟語なら、一語だけ違う熟語（look after / look for / look up）にする
- 見出し語のどの意味とも同じ意味の語（同義語）は絶対に入れない。正解が2つになるため
- 実在する語・熟語だけ。見出し語は入力のとおりに返す"""


def list_confusables(
    llm: LlmClient, words: list[tuple[str, list[str]]], model: str
) -> dict[str, list[dict[str, str]]]:
    """Headword → look-alikes as {word, meaning_ja}, for the words the AI answered."""
    request = StructuredRequest(
        CONFUSABLES_TASK_NAME,
        CONFUSABLES_TASK_DESCRIPTION,
        CONFUSABLES_SYSTEM_PROMPT,
        CONFUSABLES_SCHEMA,
        "\n".join(f"{headword}: {'／'.join(meanings)}" for headword, meanings in words),
        model,
    )
    result = _ask(llm, request)
    try:
        return {
            w["headword"]: [
                {"word": c["word"].strip(), "meaning_ja": c["meaning_ja"].strip()}
                for c in w["confusables"]
                if c["word"].strip() and c["meaning_ja"].strip()
            ]
            for w in result.data["words"]
        }
    except (KeyError, TypeError, AttributeError) as exc:
        raise AiProviderError("AIの応答形式が不正です") from exc
