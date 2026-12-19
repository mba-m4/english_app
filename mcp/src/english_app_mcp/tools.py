"""The MCP tools' behaviour, kept apart from the server so it is easy to test.

Each function returns the Japanese text Claude reads back, or raises ToolError
with a Japanese message so Claude can tell the user what went wrong.
"""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import date
from typing import Annotated, Any, Literal

from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field

from english_app_mcp.client import (
    BackendError,
    BackendUnavailableError,
    PendingWord,
    VocabApi,
    VocabDetail,
    WordRegistration,
    headword_key,
)

Cefr = Literal["A1", "A2", "B1", "B2", "C1", "C2"]

KIND_LABELS = {"word": "単語", "idiom": "熟語"}
RECALL_LABELS = {
    "new": "未学習",
    "forgotten": "覚えていない",
    "learning": "覚えかけ",
    "remembered": "覚えた",
}
SEARCH_LIMIT = 20


class WordInput(BaseModel):
    """One word or idiom to put in the word book."""

    headword: Annotated[
        str,
        Field(
            min_length=1,
            description=(
                "見出し語（辞書形）。例: went→go, dogs→dog。"
                "tired・interested のような分詞形容詞はそのまま。熟語は give up のように原形で"
            ),
        ),
    ]
    meaning_ja: Annotated[
        str, Field(min_length=1, description="この会話・例文での日本語の意味（例: 疲れた）")
    ]
    kind: Annotated[
        Literal["word", "idiom"],
        Field(description="1語なら word、2語以上の熟語・句動詞・決まり文句なら idiom"),
    ] = "word"
    part_of_speech: Annotated[
        str | None,
        Field(
            description=(
                "品詞（名詞, 動詞, 形容詞, 副詞, 代名詞, 前置詞, 接続詞, 助動詞, "
                "冠詞, 限定詞, 数詞, 間投詞, 句動詞, 熟語 のどれか）"
            )
        ),
    ] = None
    cefr: Annotated[Cefr | None, Field(description="CEFR レベル（A1〜C2）の見立て")] = None
    example_sentence: Annotated[
        str | None,
        Field(
            description=(
                "この単語が出てきた会話中の英文（そのまま引用）。アプリで例文として表示されます"
            )
        ),
    ] = None
    example_translation: Annotated[
        str | None, Field(description="example_sentence の自然な日本語訳")
    ] = None

    def registration(self) -> WordRegistration:
        return {
            "kind": self.kind,
            "headword": self.headword,
            "meaning_ja": self.meaning_ja,
            "part_of_speech": self.part_of_speech,
            "cefr": self.cefr,
            "example_sentence": self.example_sentence,
            "example_translation": self.example_translation,
        }


def _name(item: VocabDetail) -> str:
    return f"{item['headword']}（{KIND_LABELS.get(item['kind'], item['kind'])}）"


def _meanings(item: VocabDetail) -> str:
    return " / ".join(
        f"{m['meaning_ja']}（{m['part_of_speech']}）" if m["part_of_speech"] else m["meaning_ja"]
        for m in item["meanings"]
    )


def _facts(item: VocabDetail) -> str:
    state = RECALL_LABELS.get(item["recall_state"], item["recall_state"])
    return f"CEFR: {item['cefr'] or '未判定'} / 学習状態: {state} / id: {item['id']}"


def _outcome(before: VocabDetail | None, after: VocabDetail) -> str:
    if before is None:
        return "新規登録しました"
    added: list[str] = []
    if len(after["meanings"]) > len(before["meanings"]):
        added.append("意味")
    if len(after["contexts"]) > len(before["contexts"]):
        added.append("例文")
    if not added:
        return "既に登録済みです（同じ意味・例文なので変更なし）"
    return f"既存の単語に{'と'.join(added)}を追加しました"


async def _register(api: VocabApi, word: WordInput) -> tuple[VocabDetail | None, VocabDetail]:
    """Register the word, also returning how it looked before (None when new)."""
    known = await api.find(word.kind, word.headword)
    before = await api.detail(known["id"]) if known else None
    return before, await api.register(word.registration())


async def register_word(api: VocabApi, word: WordInput) -> str:
    try:
        before, after = await _register(api, word)
    except (BackendUnavailableError, BackendError) as exc:
        raise ToolError(f"登録できませんでした: {exc}") from exc
    lines = [
        f"{_outcome(before, after)}: {_name(after)}",
        f"意味: {_meanings(after)}",
        _facts(after),
    ]
    if word.example_sentence:
        translation = f" — {word.example_translation}" if word.example_translation else ""
        lines.append(f"例文: {word.example_sentence}{translation}")
    return "\n".join(lines)


async def register_words(api: VocabApi, words: list[WordInput]) -> str:
    if not words:
        raise ToolError("登録する単語が指定されていません")
    lines: list[str] = []
    failures = 0
    for word in words:
        try:
            before, after = await _register(api, word)
        except BackendUnavailableError as exc:
            done = f"（ここまでに {len(lines) - failures}件 登録済み）" if lines else ""
            raise ToolError(f"{exc}{done}") from exc
        except BackendError as exc:
            failures += 1
            lines.append(f"・{word.headword}: 失敗 — {exc}")
            continue
        lines.append(
            f"・{_name(after)}: {_outcome(before, after)} — {_meanings(after)} / {_facts(after)}"
        )
    head = f"{len(words)}件中{len(words) - failures}件を登録しました"
    if failures:
        head += f"（{failures}件失敗）"
    return "\n".join([head, *lines])


async def search_words(api: VocabApi, query: str) -> str:
    try:
        hits = await api.search(query, limit=SEARCH_LIMIT)
        # Substring search: put the word itself ahead of longer words containing it.
        wanted = headword_key(query)
        hits.sort(key=lambda hit: headword_key(hit["headword"]) != wanted)
        items = await asyncio.gather(*(api.detail(hit["id"]) for hit in hits))
    except (BackendUnavailableError, BackendError) as exc:
        raise ToolError(f"検索できませんでした: {exc}") from exc
    if not items:
        return f"「{query}」に一致する単語は単語帳に登録されていません"
    lines = [f"「{query}」の検索結果: {len(items)}件"]
    lines += [f"・{_name(item)}: {_meanings(item)} / {_facts(item)}" for item in items]
    if len(items) == SEARCH_LIMIT:
        lines.append(f"（先頭{SEARCH_LIMIT}件のみ表示しています）")
    return "\n".join(lines)


async def _call[T](action: Callable[[], Awaitable[T]], failed: str) -> T:
    """Runs a backend call, turning its errors into a Japanese ToolError."""
    try:
        return await action()
    except (BackendUnavailableError, BackendError) as exc:
        raise ToolError(f"{failed}: {exc}") from exc


def _describe(item: VocabDetail) -> str:
    """The word with numbered meanings and examples, the numbers the edit tools take."""
    lines = [f"{_name(item)} / {_facts(item)}"]
    for m in item["meanings"]:
        pos = f"（{m['part_of_speech']}）" if m["part_of_speech"] else ""
        lines.append(f"意味#{m['id']}: {m['meaning_ja']}{pos}")
    for c in item["contexts"]:
        translation = f" — {c['japanese_translation']}" if c["japanese_translation"] else ""
        lines.append(f"例文#{c['id']}: {c['english_sentence']}{translation}")
    return "\n".join(lines)


async def show_word(api: VocabApi, vocab_id: int) -> str:
    item = await _call(lambda: api.detail(vocab_id), "単語を取得できませんでした")
    return _describe(item)


async def update_word(
    api: VocabApi,
    vocab_id: int,
    *,
    headword: str | None = None,
    kind: str | None = None,
    cefr: str | None = None,
) -> str:
    changes = {
        k: v for k, v in {"headword": headword, "kind": kind, "cefr": cefr}.items() if v is not None
    }
    if not changes:
        raise ToolError("変更する項目（headword・kind・cefr のどれか）を指定してください")
    item = await _call(lambda: api.update(vocab_id, changes), "直せませんでした")
    return "直しました\n" + _describe(item)


async def update_meaning(
    api: VocabApi,
    vocab_id: int,
    meaning_id: int,
    *,
    meaning_ja: str | None = None,
    part_of_speech: str | None = None,
) -> str:
    changes = {
        k: v
        for k, v in {"meaning_ja": meaning_ja, "part_of_speech": part_of_speech}.items()
        if v is not None
    }
    if not changes:
        raise ToolError("変更する項目（meaning_ja・part_of_speech）を指定してください")
    item = await _call(
        lambda: api.update_meaning(vocab_id, meaning_id, changes), "意味を直せませんでした"
    )
    return "意味を直しました\n" + _describe(item)


async def delete_meaning(api: VocabApi, vocab_id: int, meaning_id: int) -> str:
    await _call(lambda: api.delete_meaning(vocab_id, meaning_id), "意味を削除できませんでした")
    return "意味を削除しました\n" + await show_word(api, vocab_id)


async def update_example(
    api: VocabApi,
    vocab_id: int,
    example_id: int,
    *,
    english_sentence: str | None = None,
    japanese_translation: str | None = None,
) -> str:
    changes = {
        k: v
        for k, v in {
            "english_sentence": english_sentence,
            "japanese_translation": japanese_translation,
        }.items()
        if v is not None
    }
    if not changes:
        raise ToolError("変更する項目（english_sentence・japanese_translation）を指定してください")
    item = await _call(
        lambda: api.update_context(vocab_id, example_id, changes), "例文を直せませんでした"
    )
    return "例文を直しました\n" + _describe(item)


async def delete_example(api: VocabApi, vocab_id: int, example_id: int) -> str:
    await _call(lambda: api.delete_context(vocab_id, example_id), "例文を削除できませんでした")
    return "例文を削除しました\n" + await show_word(api, vocab_id)


async def delete_word(api: VocabApi, vocab_id: int) -> str:
    item = await _call(lambda: api.detail(vocab_id), "単語が見つかりませんでした")
    await _call(lambda: api.delete(vocab_id), "削除できませんでした")
    return f"{_name(item)} を単語帳から削除しました（学習の記録も消えました）"


class LookAlikeNote(BaseModel):
    word: Annotated[str, Field(min_length=1, description="紛らわしい語（渡されたもの）")]
    note: Annotated[str, Field(min_length=1, description="その語の意味と、この語との見分け方")]


class RelatedExpression(BaseModel):
    expression: Annotated[str, Field(min_length=1, description="似た語・別の言い方・反対語")]
    note: Annotated[str, Field(min_length=1, description="この語との違い")]


class ExplanationInput(BaseModel):
    """One word's explanation, shown after a quiz question about it."""

    vocab_id: Annotated[int, Field(description="list_unexplained_words に出た id")]
    point: Annotated[
        str, Field(min_length=1, description="この語の要点を1〜2文で（コアイメージ・覚え方）")
    ]
    usage: Annotated[
        str,
        Field(
            description=(
                "品詞・語法・よく一緒に使う語。例文があれば、その文の中でこの語がどういう"
                "働きをしているか（入るのは副詞でなく形容詞、後ろは動名詞、など）"
            )
        ),
    ]
    look_alikes: Annotated[
        list[LookAlikeNote],
        Field(description="渡された紛らわしい語それぞれについて、意味とこの語との見分け方"),
    ] = []
    related: Annotated[
        list[RelatedExpression],
        Field(description="似た語・別の言い方・反対の意味の語（2〜4個）と、この語との違い"),
    ] = []

    def body(self) -> dict[str, object]:
        return self.model_dump(exclude={"vocab_id"})


def _pending_word(word: PendingWord) -> str:
    lines = [
        f"■ {word['headword']}（{KIND_LABELS.get(word['kind'], word['kind'])}）"
        f" / CEFR: {word['cefr'] or '不明'} / id: {word['id']}",
        *[f"  意味: {m}" for m in word["meanings"]],
        f"  例文: {word['example'] or 'なし'}",
        f"  紛らわしい語: {' / '.join(word['look_alikes']) or 'なし'}",
    ]
    return "\n".join(lines)


async def list_unexplained_words(api: VocabApi, limit: int) -> str:
    pending = await _call(lambda: api.pending_explanations(limit), "取得できませんでした")
    if not pending["words"]:
        return "すべての単語に解説があります"
    head = (
        f"解説がまだない単語: 残り{pending['remaining']}語（うち{len(pending['words'])}語を表示）"
    )
    return "\n".join([head, *(_pending_word(w) for w in pending["words"])])


async def save_explanations(api: VocabApi, explanations: list[ExplanationInput]) -> str:
    if not explanations:
        raise ToolError("保存する解説が指定されていません")
    lines: list[str] = []
    failures = 0
    for explanation in explanations:
        try:
            item = await api.detail(explanation.vocab_id)
            await api.save_explanation(explanation.vocab_id, explanation.body())
        except BackendUnavailableError as exc:
            raise ToolError(str(exc)) from exc
        except BackendError as exc:
            failures += 1
            lines.append(f"・id {explanation.vocab_id}: 失敗 — {exc}")
            continue
        lines.append(f"・{item['headword']}: 保存しました")
    pending = await _call(lambda: api.pending_explanations(1), "残りを数えられませんでした")
    head = f"{len(explanations)}件中{len(explanations) - failures}件を保存しました"
    return "\n".join([head, *lines, f"未作成は残り{pending['remaining']}語です"])


# ---- English diary ----

Band = Annotated[int, Field(ge=0, le=9, description="IELTS のバンド（0〜9 の整数）")]
CRITERIA = {
    "task_response": "TR",
    "coherence_cohesion": "CC",
    "lexical_resource": "LR",
    "grammatical_range_accuracy": "GRA",
}
ROLE_LABELS = {"used": "使った単語", "suggested": "覚えたい表現"}


class CriterionScore(BaseModel):
    band: Band
    comment: Annotated[str, Field(description="そのバンドにした理由（日本語で1〜2文）")] = ""


class IeltsScores(BaseModel):
    task_response: Annotated[
        CriterionScore, Field(description="Task Response: 伝えたいことが十分に書けているか")
    ]
    coherence_cohesion: Annotated[
        CriterionScore,
        Field(description="Coherence and Cohesion: 流れ・段落・つなぎ言葉"),
    ]
    lexical_resource: Annotated[
        CriterionScore, Field(description="Lexical Resource: 語彙の幅と正確さ・コロケーション")
    ]
    grammatical_range_accuracy: Annotated[
        CriterionScore,
        Field(description="Grammatical Range and Accuracy: 文法の幅と正確さ"),
    ]


class CorrectionInput(BaseModel):
    original: Annotated[str, Field(min_length=1, description="学習者が書いた部分（そのまま）")]
    corrected: Annotated[str, Field(description="直した後の部分")]
    category: Annotated[
        Literal["grammar", "vocabulary", "naturalness", "spelling", "punctuation"],
        Field(
            description="grammar 文法 / vocabulary 語彙・語法 / naturalness 自然さ / "
            "spelling 綴り / punctuation 句読点"
        ),
    ]
    explanation: Annotated[str, Field(description="なぜ直すのかの解説（日本語）")]
    lesson_id: Annotated[
        int | None,
        Field(
            description="この直しに当たる英文法の講義の #番号（show_syllabus grammar）。"
            "文法の直しは分かる限り付ける（弱点を講義ごとに数えるため）"
        ),
    ] = None


class ModelNoteInput(BaseModel):
    corrected: Annotated[
        str,
        Field(description="添削後の日記の該当部分（そのまま）。お手本で新しく足した内容なら空"),
    ] = ""
    model: Annotated[str, Field(min_length=1, description="お手本の該当部分（そのまま）")]
    explanation: Annotated[
        str,
        Field(
            min_length=1,
            description="添削版も正しいのに、なぜお手本の方が良いのか（日本語。"
            "自然さ・情報量・つながり・語彙の幅など）",
        ),
    ]


class DiaryWordInput(BaseModel):
    role: Annotated[
        Literal["used", "suggested"],
        Field(description="used: 学習者が日記で使った語 / suggested: 添削・お手本で覚えてほしい語"),
    ]
    kind: Annotated[
        Literal["word", "idiom"], Field(description="1語なら word、熟語・句動詞なら idiom")
    ] = "word"
    headword: Annotated[str, Field(min_length=1, description="見出し語（辞書形）")]
    meaning_ja: Annotated[str, Field(min_length=1, description="この日記での日本語の意味")]
    part_of_speech: Annotated[str | None, Field(description="品詞（名詞, 動詞, 形容詞 など）")] = (
        None
    )
    cefr: Annotated[Cefr | None, Field(description="CEFR レベルの見立て")] = None
    example_sentence: Annotated[
        str | None,
        Field(description="この語が出てくる文。used は添削後の日記の文、suggested はお手本の文"),
    ] = None
    example_translation: Annotated[str | None, Field(description="その文の日本語訳")] = None


class DiaryInput(BaseModel):
    written_on: Annotated[
        date | None, Field(description="日記の日付（YYYY-MM-DD）。省略すると今日")
    ] = None
    original_text: Annotated[str, Field(min_length=1, description="学習者が書いた英文（そのまま）")]
    corrected_text: Annotated[
        str, Field(min_length=1, description="添削後の英文（学習者の文を活かして直したもの）")
    ]
    model_text: Annotated[
        str, Field(min_length=1, description="同じ内容をあなたが書くならこう、というお手本の英文")
    ]
    model_translation: Annotated[str, Field(description="お手本の日本語訳")] = ""
    comment: Annotated[str, Field(description="総評（良かった点と次に気をつける点、日本語）")] = ""
    scores: IeltsScores
    corrections: Annotated[list[CorrectionInput], Field(description="直した箇所の一覧")] = []
    model_notes: Annotated[
        list[ModelNoteInput],
        Field(description="お手本が添削版より良い点（2〜5個）"),
    ] = []
    words: Annotated[
        list[DiaryWordInput], Field(description="単語帳に自動登録する語（used と suggested）")
    ] = []


class DiaryUpdateInput(BaseModel):
    """Only the fields to change; a list replaces the whole list."""

    written_on: date | None = None
    original_text: str | None = None
    corrected_text: str | None = None
    model_text: str | None = None
    model_translation: str | None = None
    comment: str | None = None
    scores: IeltsScores | None = None
    corrections: list[CorrectionInput] | None = None
    model_notes: list[ModelNoteInput] | None = None
    words: list[DiaryWordInput] | None = None


def _bands(diary: dict[str, Any]) -> str:
    scores = diary["scores"]
    parts = " / ".join(f"{label} {scores[name]['band']}" for name, label in CRITERIA.items())
    return f"Overall {diary['overall_band']:.1f}（{parts}）"


def _diary_words(diary: dict[str, Any]) -> list[str]:
    lines = []
    for role, label in ROLE_LABELS.items():
        words = [w["headword"] for w in diary["words"] if w["role"] == role]
        if words:
            lines.append(f"{label}: {', '.join(words)}")
    return lines


def _describe_diary(diary: dict[str, Any]) -> str:
    lines = [
        f"日記#{diary['id']} {diary['written_on']} / {_bands(diary)}",
        f"■ 書いた英文\n{diary['original_text']}",
        f"■ 添削後\n{diary['corrected_text']}",
    ]
    if diary["corrections"]:
        lines.append("■ 直したところ")
        lines += [
            f"・{c['original']} → {c['corrected']}（{c['category']}）: {c['explanation']}"
            for c in diary["corrections"]
        ]
    lines.append(f"■ お手本\n{diary['model_text']}")
    if diary["model_translation"]:
        lines.append(diary["model_translation"])
    if diary.get("model_notes"):
        lines.append("■ 添削版との違い")
        lines += [
            f"・{n['corrected']} → {n['model']}: {n['explanation']}"
            if n["corrected"]
            else f"・＋ {n['model']}: {n['explanation']}"
            for n in diary["model_notes"]
        ]
    if diary["comment"]:
        lines.append(f"■ 総評\n{diary['comment']}")
    for name, label in CRITERIA.items():
        score = diary["scores"][name]
        if score["comment"]:
            lines.append(f"{label} {score['band']}: {score['comment']}")
    return "\n".join([*lines, *_diary_words(diary)])


async def save_diary(api: VocabApi, diary: DiaryInput) -> str:
    saved = await _call(
        lambda: api.create_diary(diary.model_dump(mode="json", exclude_none=True)),
        "日記を保存できませんでした",
    )
    lines = [f"{saved['written_on']} の日記を保存しました（日記#{saved['id']}）", _bands(saved)]
    lines += _diary_words(saved)
    if saved["words"]:
        lines.append(f"→ {len(saved['words'])}語を単語帳に登録しました（例文はこの日記の文）")
    return "\n".join(lines)


async def list_diaries(api: VocabApi) -> str:
    diaries = await _call(api.diaries, "日記を取得できませんでした")
    if not diaries:
        return "まだ日記がありません"
    return "\n".join(
        f"#{d['id']} {d['written_on']} Overall {d['overall_band']:.1f}"
        f"（直し{d['correction_count']}件・単語{d['word_count']}語）— {d['excerpt']}"
        for d in diaries
    )


async def show_diary(api: VocabApi, diary_id: int) -> str:
    diary = await _call(lambda: api.diary(diary_id), "日記を取得できませんでした")
    return _describe_diary(diary)


async def update_diary(api: VocabApi, diary_id: int, changes: DiaryUpdateInput) -> str:
    body = changes.model_dump(mode="json", exclude_none=True)
    if not body:
        raise ToolError("変更する項目を指定してください")
    diary = await _call(lambda: api.update_diary(diary_id, body), "日記を直せませんでした")
    return "直しました\n" + _describe_diary(diary)


async def delete_diary(api: VocabApi, diary_id: int) -> str:
    diary = await _call(lambda: api.diary(diary_id), "日記が見つかりませんでした")
    await _call(lambda: api.delete_diary(diary_id), "日記を削除できませんでした")
    return f"{diary['written_on']} の日記（#{diary_id}）を削除しました（単語帳の単語は残ります）"
