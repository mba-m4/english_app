"""Register the words and idioms of saved phrases in the word book."""

import json
from datetime import datetime

from fastapi import status
from sqlalchemy import ColumnElement, func, or_, select, tuple_
from sqlalchemy.orm import Session

from app.core.db import escape_like
from app.core.errors import AppError
from app.models import (
    Expression,
    Tag,
    VocabContext,
    VocabItem,
    VocabMeaning,
    VocabOccurrence,
    vocab_tags,
)
from app.models.vocab import CEFR_LEVELS, VOCAB_KINDS
from app.schemas.ai import WordExplanation, WordExplanationResponse
from app.schemas.tag import TagRead
from app.schemas.vocab import (
    BatchFill,
    CefrFilter,
    ContextSource,
    ContextUpdate,
    MeaningUpdate,
    PendingExplanation,
    PendingExplanations,
    SuggestedVocab,
    TagCount,
    VocabContextRead,
    VocabDetail,
    VocabExample,
    VocabKind,
    VocabList,
    VocabMeaningRead,
    VocabOccurrenceRead,
    VocabOverview,
    VocabSummary,
    VocabUpdate,
    WordRegistration,
)
from app.services.ai_service import WordFacts, explain_word, list_confusables, transcribe_words
from app.services.cloze import cloze_of
from app.services.llm.base import LlmClient
from app.services.parts_of_speech import to_japanese
from app.services.tag_service import resolve_tags
from app.services.vocab_extract import extract_lemmas

Key = tuple[str, str]  # (kind, headword_key)


def display_headword(headword: str) -> str:
    """The headword as written, spacing and quotes tidied: proper nouns and acronyms
    (Rhodes Scholar, ATAR) keep their capitals."""
    text = " ".join(headword.replace("’", "'").split())
    return "I" if text.lower() == "i" else text


def headword_key(headword: str) -> str:
    """What makes two headwords the same word: capitals don't count."""
    return display_headword(headword).lower()


def _as_written(v: SuggestedVocab) -> str:
    """The AI's headword, without a capital it only has at the start ("Get on someone's
    nerves") when the phrase itself writes the word in lowercase."""
    headword = display_headword(v.headword)
    if headword[:1].isupper() and v.surface[:1].islower() and headword != "I":
        return headword[0].lower() + headword[1:]
    return headword


def _key_of(item: VocabItem) -> Key:
    return (item.kind, headword_key(item.headword))


def _wanted(
    expression: Expression, vocabulary: list[SuggestedVocab]
) -> list[tuple[Key, str, list[SuggestedVocab]]]:
    """Every word/idiom in the expression: its key, how to write it, and the AI's info
    (one per meaning)."""
    info: dict[Key, list[SuggestedVocab]] = {}
    for v in vocabulary:
        info.setdefault((v.kind, headword_key(v.headword)), []).append(v)
    headwords = {v.surface: _as_written(v) for v in vocabulary if v.kind == "word"}
    # The phrase and its example sentences: every new word in either is registered.
    texts = [expression.english_text, *(e.english_sentence for e in expression.example_sentences)]
    written: dict[Key, str] = {}
    for text in texts:
        for lemma in extract_lemmas(text, headwords):
            written.setdefault(("word", headword_key(lemma)), lemma)
    # The AI may list words the splitter missed, and idioms it can't find at all.
    for key, infos in info.items():
        written.setdefault(key, _as_written(infos[0]))
    return [(key, text, info.get(key, [])) for key, text in written.items()]


def register_vocabulary(
    db: Session,
    expressions: list[tuple[Expression, list[SuggestedVocab]]],
    tags: list[Tag],
) -> None:
    """Get-or-create a VocabItem for each word/idiom and link it to the expression.

    Known items are not duplicated: a new meaning is appended only if it differs, and
    an undetermined CEFR level is filled in; a level already set is kept.
    """
    wanted = [
        (expression, _wanted(expression, vocabulary)) for expression, vocabulary in expressions
    ]
    all_keys = {key for _, words in wanted for key, _, _ in words}
    if not all_keys:
        return
    items: dict[Key, VocabItem] = {
        _key_of(item): item
        for item in db.scalars(
            select(VocabItem).where(
                tuple_(VocabItem.kind, func.lower(VocabItem.headword)).in_(all_keys)
            )
        )
    }

    for expression, words in wanted:
        for key, written, infos in words:
            item = items.get(key)
            if item is None:
                item = VocabItem(kind=key[0], headword=written)
                db.add(item)
                items[key] = item
            # The occurrence keeps the first meaning: the one the phrase uses.
            meanings = [add_meaning(item, info.meaning_ja, info.part_of_speech) for info in infos]
            meaning = next(iter(meanings), None)
            if infos and item.cefr is None:
                item.cefr = infos[0].cefr
            if not any(o.expression is expression for o in item.occurrences):
                item.occurrences.append(VocabOccurrence(expression=expression, meaning=meaning))
            item.tags.extend(tag for tag in tags if tag not in item.tags)


def add_meaning(item: VocabItem, meaning_ja: str, part_of_speech: str | None) -> VocabMeaning:
    """The item's meaning with this text, appended if it is new."""
    text = meaning_ja.strip()
    for meaning in item.meanings:
        if meaning.meaning_ja == text:
            return meaning
    meaning = VocabMeaning(meaning_ja=text, part_of_speech=to_japanese(part_of_speech))
    item.meanings.append(meaning)
    return meaning


def register_word(
    db: Session,
    data: WordRegistration,
    source: ContextSource,
    conversation_id: int | None = None,
    diary_id: int | None = None,
    essay_id: int | None = None,
    commit: bool = True,
) -> VocabItem:
    """Get-or-create the word, add its meaning and the sentence it was met in.

    Like phrase registration: a known word gets a new meaning only if it differs, a
    judged level is kept, and the same sentence is not stored twice.
    """
    item = find_item(db, data.kind, data.headword)
    if item is None:
        item = VocabItem(kind=data.kind, headword=display_headword(data.headword))
        db.add(item)
    add_meaning(item, data.meaning_ja, data.part_of_speech)
    if item.cefr is None:
        item.cefr = data.cefr
    sentence = (data.example_sentence or "").strip()
    if sentence and all(c.english_sentence != sentence for c in item.contexts):
        item.contexts.append(
            VocabContext(
                english_sentence=sentence,
                japanese_translation=(data.example_translation or "").strip(),
                source=source,
                conversation_id=conversation_id,
                diary_id=diary_id,
                essay_id=essay_id,
            )
        )
    if commit:
        db.commit()
    return item


class VocabNotFoundError(AppError):
    def __init__(self, vocab_id: int) -> None:
        super().__init__(
            status.HTTP_404_NOT_FOUND, "VOCAB_NOT_FOUND", "指定された単語が見つかりません"
        )


def find_item(db: Session, kind: str, headword: str) -> VocabItem | None:
    return db.scalar(
        select(VocabItem).where(
            VocabItem.kind == kind, func.lower(VocabItem.headword) == headword_key(headword)
        )
    )


def get_item(db: Session, vocab_id: int) -> VocabItem:
    item = db.get(VocabItem, vocab_id)
    if item is None:
        raise VocabNotFoundError(vocab_id)
    return item


def _conditions(
    kind: VocabKind | None,
    cefr: CefrFilter | None,
    tag_id: int | None,
    query: str | None,
    since: datetime | None,
) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = []
    if since is not None:
        conditions.append(VocabItem.created_at >= since)
    if kind is not None:
        conditions.append(VocabItem.kind == kind)
    if cefr == "none":
        conditions.append(VocabItem.cefr.is_(None))
    elif cefr is not None:
        conditions.append(VocabItem.cefr == cefr)
    if tag_id is not None:
        conditions.append(VocabItem.tags.any(Tag.id == tag_id))
    if query:
        pattern = f"%{escape_like(query)}%"
        conditions.append(
            or_(
                VocabItem.headword.ilike(pattern, escape="\\"),
                VocabItem.meanings.any(VocabMeaning.meaning_ja.ilike(pattern, escape="\\")),
            )
        )
    return conditions


def list_items(
    db: Session,
    *,
    kind: VocabKind | None = None,
    cefr: CefrFilter | None = None,
    tag_id: int | None = None,
    query: str | None = None,
    since: datetime | None = None,
    page: int = 1,
    page_size: int = 50,
) -> VocabList:
    conditions = _conditions(kind, cefr, tag_id, query, since)
    total = db.scalar(select(func.count()).select_from(VocabItem).where(*conditions)) or 0
    items = db.scalars(
        select(VocabItem)
        .where(*conditions)
        .order_by(VocabItem.created_at.desc(), VocabItem.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return VocabList(
        items=[
            VocabSummary(
                id=item.id,
                kind=item.kind,  # type: ignore[arg-type]
                headword=item.headword,
                cefr=item.cefr,  # type: ignore[arg-type]
                meanings=[m.meaning_ja for m in item.meanings],
                occurrence_count=len(item.occurrences),
                tags=[TagRead.model_validate(t) for t in item.tags],
            )
            for item in items
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


def overview(db: Session) -> VocabOverview:
    kinds = dict(db.execute(select(VocabItem.kind, func.count()).group_by(VocabItem.kind)).all())
    levels = dict(db.execute(select(VocabItem.cefr, func.count()).group_by(VocabItem.cefr)).all())
    tag_counts = db.execute(
        select(Tag, func.count(vocab_tags.c.vocab_item_id))
        .outerjoin(vocab_tags, vocab_tags.c.tag_id == Tag.id)
        .group_by(Tag.id)
        .order_by(Tag.id)
    ).all()
    # Every tag is listed, even with no words yet, so each scene gets a tile.
    return VocabOverview.model_validate(
        {
            "total": sum(kinds.values()),
            "kinds": {kind: kinds.get(kind, 0) for kind in VOCAB_KINDS},
            "cefr": {level: levels.get(level, 0) for level in CEFR_LEVELS}
            | {"none": levels.get(None, 0)},
            "tags": [
                TagCount(id=tag.id, name=tag.name, color=tag.color, kind=tag.kind, count=count)
                for tag, count in tag_counts
            ],
        }
    )


def detail(db: Session, vocab_id: int) -> VocabDetail:
    item = get_item(db, vocab_id)
    occurrences = sorted(item.occurrences, key=lambda o: o.expression_id, reverse=True)
    return VocabDetail(
        id=item.id,
        kind=item.kind,  # type: ignore[arg-type]
        headword=item.headword,
        cefr=item.cefr,  # type: ignore[arg-type]
        ipa=item.ipa or None,
        explanation=(
            WordExplanation.model_validate_json(item.explanation) if item.explanation else None
        ),
        meanings=[VocabMeaningRead.model_validate(m) for m in item.meanings],
        tags=[TagRead.model_validate(t) for t in item.tags],
        contexts=[VocabContextRead.model_validate(c) for c in item.contexts],
        occurrences=[
            VocabOccurrenceRead(
                expression_id=o.expression_id,
                english_text=o.expression.english_text,
                entry_id=o.expression.entry_id,
                japanese_text=o.expression.entry.japanese_text,
                meaning_ja=o.meaning.meaning_ja if o.meaning else None,
                examples=[
                    VocabExample(
                        english_sentence=e.english_sentence,
                        japanese_translation=e.japanese_translation,
                    )
                    for e in o.expression.example_sentences
                ],
            )
            for o in occurrences
        ],
    )


class VocabAlreadyExistsError(AppError):
    def __init__(self, vocab_id: int) -> None:
        super().__init__(
            status.HTTP_409_CONFLICT,
            "VOCAB_ALREADY_EXISTS",
            "同じ単語がすでに登録されています",
            {"vocab_id": vocab_id},
        )


class MeaningNotFoundError(AppError):
    def __init__(self) -> None:
        super().__init__(
            status.HTTP_404_NOT_FOUND, "MEANING_NOT_FOUND", "指定された意味が見つかりません"
        )


class MeaningAlreadyExistsError(AppError):
    def __init__(self) -> None:
        super().__init__(
            status.HTTP_409_CONFLICT, "MEANING_ALREADY_EXISTS", "同じ意味がすでにあります"
        )


class LastMeaningError(AppError):
    def __init__(self) -> None:
        super().__init__(
            status.HTTP_409_CONFLICT,
            "LAST_MEANING",
            "最後の意味は消せません。単語ごと削除するか、意味を書き換えてください",
        )


class ContextNotFoundError(AppError):
    def __init__(self) -> None:
        super().__init__(
            status.HTTP_404_NOT_FOUND, "CONTEXT_NOT_FOUND", "指定された例文が見つかりません"
        )


def update_item(db: Session, vocab_id: int, data: VocabUpdate) -> VocabDetail:
    item = get_item(db, vocab_id)
    if data.headword is not None or data.kind is not None:
        kind = data.kind or item.kind
        headword = display_headword(data.headword or item.headword)
        other = find_item(db, kind, headword)
        if other is not None and other.id != item.id:
            raise VocabAlreadyExistsError(other.id)
        item.kind, item.headword = kind, headword
    if "cefr" in data.model_fields_set:
        item.cefr = data.cefr
    if data.tag_ids is not None:
        item.tags = resolve_tags(db, data.tag_ids)
    db.commit()
    return detail(db, vocab_id)


def delete_item(db: Session, vocab_id: int) -> None:
    db.delete(get_item(db, vocab_id))
    db.commit()


def _meaning(item: VocabItem, meaning_id: int) -> VocabMeaning:
    meaning = next((m for m in item.meanings if m.id == meaning_id), None)
    if meaning is None:
        raise MeaningNotFoundError()
    return meaning


def update_meaning(db: Session, vocab_id: int, meaning_id: int, data: MeaningUpdate) -> VocabDetail:
    item = get_item(db, vocab_id)
    meaning = _meaning(item, meaning_id)
    if data.meaning_ja is not None:
        text = data.meaning_ja.strip()
        if any(m.meaning_ja == text and m.id != meaning.id for m in item.meanings):
            raise MeaningAlreadyExistsError()
        meaning.meaning_ja = text
    if "part_of_speech" in data.model_fields_set:
        meaning.part_of_speech = to_japanese(data.part_of_speech)
    db.commit()
    return detail(db, vocab_id)


def delete_meaning(db: Session, vocab_id: int, meaning_id: int) -> None:
    """Remove a wrong meaning; the last one stays (a word with none can't be studied)."""
    item = get_item(db, vocab_id)
    meaning = _meaning(item, meaning_id)
    if len(item.meanings) == 1:
        raise LastMeaningError()
    item.meanings.remove(meaning)
    db.commit()


class ContextAlreadyExistsError(AppError):
    def __init__(self) -> None:
        super().__init__(
            status.HTTP_409_CONFLICT, "CONTEXT_ALREADY_EXISTS", "同じ例文がすでにあります"
        )


def _context(item: VocabItem, context_id: int) -> VocabContext:
    context = next((c for c in item.contexts if c.id == context_id), None)
    if context is None:
        raise ContextNotFoundError()
    return context


def update_context(db: Session, vocab_id: int, context_id: int, data: ContextUpdate) -> VocabDetail:
    item = get_item(db, vocab_id)
    context = _context(item, context_id)
    if data.english_sentence is not None:
        sentence = data.english_sentence.strip()
        if any(c.english_sentence == sentence and c.id != context.id for c in item.contexts):
            raise ContextAlreadyExistsError()
        context.english_sentence = sentence
    if data.japanese_translation is not None:
        context.japanese_translation = data.japanese_translation.strip()
    db.commit()
    return detail(db, vocab_id)


def delete_context(db: Session, vocab_id: int, context_id: int) -> None:
    item = get_item(db, vocab_id)
    item.contexts.remove(_context(item, context_id))
    db.commit()


def backfill_from_entries(db: Session) -> int:
    """Register the words of every saved phrase and its example sentences that are not
    in the word book yet (phrases saved before the word book, or before example words
    were registered). Known words are left as they are, so running it again adds
    nothing. Without AI info the new words stay undetermined. Returns the new item count.
    """
    before = db.scalar(select(func.count()).select_from(VocabItem)) or 0
    expressions = db.scalars(select(Expression).order_by(Expression.id)).all()
    for expression in expressions:
        register_vocabulary(db, [(expression, [])], expression.entry.tags)
        # Flush so the next expression finds the items this one created.
        db.flush()
    db.commit()
    after = db.scalar(select(func.count()).select_from(VocabItem)) or 0
    return after - before


PRONUNCIATION_BATCH = 100


def fill_pronunciations(db: Session, llm: LlmClient, model: str) -> BatchFill:
    """Ask the AI for the IPA of up to one batch of words that have none yet."""
    missing = select(VocabItem).where(VocabItem.ipa.is_(None)).order_by(VocabItem.id)
    batch = list(db.scalars(missing.limit(PRONUNCIATION_BATCH)))
    if batch:
        found = transcribe_words(llm, [i.headword for i in batch], model)
        for item in batch:
            item.ipa = found.get(item.headword, "")
        db.commit()
    remaining = db.scalar(select(func.count()).select_from(missing.subquery())) or 0
    return BatchFill(filled=sum(1 for i in batch if i.ipa), remaining=remaining)


CONFUSABLES_BATCH = 40
FUNCTION_PARTS_OF_SPEECH = {
    "代名詞",
    "前置詞",
    "接続詞",
    "助動詞",
    "冠詞",
    "限定詞",
    "数詞",
    "間投詞",
}


def _function_word(item: VocabItem) -> bool:
    parts = {m.part_of_speech for m in item.meanings}
    return item.kind == "word" and parts <= FUNCTION_PARTS_OF_SPEECH


def fill_confusables(db: Session, llm: LlmClient, model: str) -> BatchFill:
    """Ask the AI for look-alike wrong choices for one batch of studyable words."""
    missing = (
        select(VocabItem)
        .where(VocabItem.confusables.is_(None), VocabItem.meanings.any())
        .order_by(VocabItem.id)
    )
    batch = list(db.scalars(missing.limit(CONFUSABLES_BATCH)))
    # Pronouns, prepositions and the like have better look-alikes in the word book
    # (her / they / we) than the AI makes up from spelling.
    asked = [i for i in batch if not _function_word(i)]
    found = (
        list_confusables(
            llm, [(i.headword, [m.meaning_ja for m in i.meanings]) for i in asked], model
        )
        if asked
        else {}
    )
    for item in batch:
        item.confusables = json.dumps(found.get(item.headword, []), ensure_ascii=False)
    db.commit()
    remaining = db.scalar(select(func.count()).select_from(missing.subquery())) or 0
    filled = sum(1 for i in batch if i.confusables != "[]")
    return BatchFill(filled=filled, remaining=remaining)


def sentences_of(item: VocabItem) -> list[tuple[str, str]]:
    """The word's sentences and their Japanese: translated phrases, their examples, chats."""
    expressions = [o.expression for o in sorted(item.occurrences, key=lambda o: o.expression_id)]
    return (
        [(e.english_text, e.entry.japanese_text) for e in expressions]
        + [
            (x.english_sentence, x.japanese_translation)
            for e in expressions
            for x in e.example_sentences
        ]
        + [(c.english_sentence, c.japanese_translation) for c in item.contexts]
    )


def _facts(item: VocabItem) -> WordFacts:
    """What the word book knows about a word, for whoever explains it."""
    sentences = sentences_of(item)
    # The sentence a question blanks the word in, so the usage note fits the quiz.
    blanked = cloze_of(item.headword, sentences)
    example = next((s for s, t in sentences if cloze_of(item.headword, [(s, t)]) == blanked), None)
    return WordFacts(
        headword=item.headword,
        meanings=[
            f"{m.part_of_speech}: {m.meaning_ja}" if m.part_of_speech else m.meaning_ja
            for m in item.meanings
        ],
        cefr=item.cefr,
        example=example or (sentences[0][0] if sentences else None),
        look_alikes=[c["word"] for c in json.loads(item.confusables or "[]")],
    )


def explain(db: Session, llm: LlmClient, model: str, vocab_id: int) -> WordExplanationResponse:
    """The AI's explanation of a word: made on the first request, then kept with the word."""
    item = get_item(db, vocab_id)
    if item.explanation is not None:
        return WordExplanationResponse(**json.loads(item.explanation), cached=True)
    facts = _facts(item)
    explanation = explain_word(llm, facts, model)
    item.explanation = explanation.model_dump_json()
    db.commit()
    return WordExplanationResponse(**explanation.model_dump(), cached=False)


def pending_explanations(db: Session, limit: int) -> PendingExplanations:
    """Studyable words with no explanation yet, for one to be written elsewhere."""
    missing = (
        select(VocabItem)
        .where(VocabItem.explanation.is_(None), VocabItem.meanings.any())
        .order_by(VocabItem.id)
    )
    words = []
    for item in db.scalars(missing.limit(limit)):
        facts = _facts(item)
        words.append(
            PendingExplanation(
                id=item.id,
                headword=item.headword,
                kind=item.kind,  # type: ignore[arg-type]
                cefr=item.cefr,
                meanings=facts.meanings,
                example=facts.example,
                look_alikes=facts.look_alikes,
            )
        )
    remaining = db.scalar(select(func.count()).select_from(missing.subquery())) or 0
    return PendingExplanations(words=words, remaining=remaining)


def save_explanation(
    db: Session, vocab_id: int, explanation: WordExplanation
) -> WordExplanationResponse:
    """Keep an explanation written outside the app; it replaces any earlier one."""
    item = get_item(db, vocab_id)
    item.explanation = explanation.model_dump_json()
    db.commit()
    return WordExplanationResponse(**explanation.model_dump(), cached=True)
