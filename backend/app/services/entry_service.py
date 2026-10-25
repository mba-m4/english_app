from datetime import date, timedelta

from fastapi import status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.clock import local_midnight_utc
from app.core.config import settings
from app.core.errors import AppError
from app.models import Entry, ExampleSentence, Expression, Tag, entry_tags
from app.schemas.entry import (
    AddedWithin,
    EntryCreate,
    EntryList,
    EntrySort,
    EntrySummary,
    EntryType,
    EntryUpdate,
    ExpressionCreate,
)
from app.services.embedding_service import Embedder, SimilarEntry, embed_entries, find_similar
from app.services.tag_service import resolve_tags
from app.services.text_similarity import (
    bigram_dice,
    is_kana_heavy,
    is_kana_only,
    same_text_key,
)
from app.services.vocab_service import register_vocabulary


def build_expression(data: ExpressionCreate) -> Expression:
    return Expression(
        english_text=data.english_text,
        formality=data.formality,
        nuance=data.nuance,
        source=data.source,
        example_sentences=[
            ExampleSentence(
                english_sentence=s.english_sentence,
                japanese_translation=s.japanese_translation,
            )
            for s in data.example_sentences
        ],
    )


class EntryAlreadyExistsError(AppError):
    def __init__(self, entry_id: int) -> None:
        super().__init__(
            status.HTTP_409_CONFLICT,
            "ENTRY_ALREADY_EXISTS",
            "同じ日本語のフレーズがすでに登録されています",
            {"entry_id": entry_id},
        )


def _ensure_text_is_new(db: Session, japanese_text: str, exclude_entry_id: int | None) -> None:
    key = same_text_key(japanese_text)
    for entry_id, text in db.execute(select(Entry.id, Entry.japanese_text)):
        if entry_id != exclude_entry_id and same_text_key(text) == key:
            raise EntryAlreadyExistsError(entry_id)


def create_entry(db: Session, data: EntryCreate, embedder: Embedder) -> Entry:
    _ensure_text_is_new(db, data.japanese_text, exclude_entry_id=None)
    entry = Entry(
        type=data.type,
        japanese_text=data.japanese_text,
        note=data.note,
        tags=resolve_tags(db, data.tag_ids),
        expressions=[build_expression(e) for e in data.expressions],
    )
    db.add(entry)
    register_vocabulary(
        db,
        [(e, d.vocabulary) for e, d in zip(entry.expressions, data.expressions, strict=True)],
        entry.tags,
    )
    embed_entries(db, embedder, [entry])
    db.commit()
    db.refresh(entry)
    return entry


class EntryNotFoundError(AppError):
    def __init__(self, entry_id: int) -> None:
        super().__init__(
            status.HTTP_404_NOT_FOUND,
            "ENTRY_NOT_FOUND",
            "指定されたentryが見つかりません",
            {"entry_id": entry_id},
        )


def get_entry(db: Session, entry_id: int) -> Entry:
    entry = db.get(Entry, entry_id)
    if entry is None:
        raise EntryNotFoundError(entry_id)
    return entry


def _escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


WEEK_DAYS = 7


def list_entries(
    db: Session,
    query: str | None,
    page: int,
    page_size: int,
    tag_id: int | None = None,
    *,
    today: date,
    sort: EntrySort = "newest",
    added: AddedWithin | None = None,
    entry_type: EntryType | None = None,
) -> EntryList:
    conditions = []
    if entry_type is not None:
        conditions.append(Entry.type == entry_type)
    if added is not None:
        first_day = today if added == "today" else today - timedelta(days=WEEK_DAYS - 1)
        conditions.append(Entry.created_at >= local_midnight_utc(first_day))
    if tag_id is not None:
        conditions.append(Entry.tags.any(Tag.id == tag_id))
    if query:
        pattern = f"%{_escape_like(query)}%"
        conditions.append(
            or_(
                Entry.japanese_text.ilike(pattern, escape="\\"),
                Entry.expressions.any(Expression.english_text.ilike(pattern, escape="\\")),
            )
        )

    total = db.scalar(select(func.count()).select_from(Entry).where(*conditions)) or 0

    expression_count = (
        select(func.count(Expression.id))
        .where(Expression.entry_id == Entry.id)
        .correlate(Entry)
        .scalar_subquery()
    )
    first_expression = (
        select(Expression.english_text)
        .where(Expression.entry_id == Entry.id)
        .order_by(Expression.id)
        .limit(1)
        .correlate(Entry)
        .scalar_subquery()
    )
    rows = db.execute(
        select(
            Entry.id,
            Entry.type,
            Entry.japanese_text,
            expression_count,
            first_expression,
            Entry.created_at,
        )
        .where(*conditions)
        .order_by(
            *(
                (Entry.created_at.desc(), Entry.id.desc())
                if sort == "newest"
                else (Entry.created_at, Entry.id)
            )
        )
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()

    tags_by_entry: dict[int, list[Tag]] = {id_: [] for id_, *_ in rows}
    for entry_id, tag in db.execute(
        select(entry_tags.c.entry_id, Tag)
        .join(Tag, Tag.id == entry_tags.c.tag_id)
        .where(entry_tags.c.entry_id.in_(tags_by_entry))
        .order_by(Tag.name)
    ).all():
        tags_by_entry[entry_id].append(tag)

    return EntryList(
        items=[
            EntrySummary.model_validate(
                {
                    "id": id_,
                    "type": type_,
                    "japanese_text": text,
                    "expression_count": count,
                    "first_expression": first,
                    "tags": tags_by_entry[id_],
                    "created_at": created_at,
                },
                from_attributes=True,
            )
            for id_, type_, text, count, first, created_at in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


def update_entry(db: Session, entry_id: int, data: EntryUpdate, embedder: Embedder) -> Entry:
    entry = get_entry(db, entry_id)
    changes = data.model_dump(exclude_unset=True)
    if "japanese_text" in changes:
        _ensure_text_is_new(db, changes["japanese_text"], exclude_entry_id=entry.id)
    if "tag_ids" in changes:
        entry.tags = resolve_tags(db, changes.pop("tag_ids"))
    for field, value in changes.items():
        setattr(entry, field, value)
    if "japanese_text" in changes:
        embed_entries(db, embedder, [entry])
    db.commit()
    db.refresh(entry)
    return entry


def delete_entry(db: Session, entry_id: int) -> None:
    db.delete(get_entry(db, entry_id))
    db.commit()


def find_duplicates(db: Session, embedder: Embedder, japanese_text: str) -> list[SimilarEntry]:
    # The embedding model alone confuses some unrelated hiragana-only phrases
    # (e.g. おなかすいた vs イライラする scores ~0.94), so near-duplicates must also
    # share characters. Spelling variants (疲れた/疲れたー, イライラ/いらいら) do.
    candidates = find_similar(
        db, embedder, japanese_text, min_similarity=settings.duplicate_threshold
    )
    return [
        c
        for c in candidates
        if bigram_dice(c.japanese_text, japanese_text) >= settings.duplicate_min_char_overlap
    ]


def find_related(db: Session, embedder: Embedder, entry: Entry) -> list[SimilarEntry]:
    # Near-duplicates the user chose to keep as separate entries are listed too.
    candidates = find_similar(
        db,
        embedder,
        entry.japanese_text,
        min_similarity=settings.similar_threshold,
        exclude_entry_id=entry.id,
    )
    return [c for c in candidates if _plausibly_related(entry.japanese_text, c)]


def _plausibly_related(text: str, candidate: SimilarEntry) -> bool:
    # The embedding model scores short kana-only phrases alike whatever they mean,
    # also against kanji phrases, so for those only shared characters are trusted.
    # Phrases with just a kanji or two drift together less, but still up to ~0.85
    # (嬉しい/帰りたい), while real paraphrases score higher (腹へった/お腹すいた ~0.99).
    other = candidate.japanese_text
    shares_characters = bigram_dice(text, other) >= settings.similar_kana_min_char_overlap
    if is_kana_only(text) or is_kana_only(other):
        return shares_characters
    if is_kana_heavy(text) or is_kana_heavy(other):
        return shares_characters or candidate.similarity >= settings.similar_kana_heavy_threshold
    return True


def add_expressions(db: Session, entry_id: int, expressions: list[ExpressionCreate]) -> Entry:
    entry = get_entry(db, entry_id)
    added = [build_expression(e) for e in expressions]
    entry.expressions.extend(added)
    register_vocabulary(
        db, [(e, d.vocabulary) for e, d in zip(added, expressions, strict=True)], entry.tags
    )
    db.commit()
    db.refresh(entry)
    return entry
