"""The English diary: kept as Claude corrected it, its words put in the word book."""

import math
from datetime import date

from fastapi import status
from sqlalchemy import select, update
from sqlalchemy.orm import Session, object_session

from app.core.errors import AppError
from app.models import (
    DiaryCorrection,
    DiaryEntry,
    DiaryModelNote,
    DiaryScore,
    DiaryWord,
    VocabContext,
)
from app.models.diary import IELTS_CRITERIA
from app.schemas.diary import (
    CriterionScore,
    DiaryCorrectionIn,
    DiaryCorrectionRead,
    DiaryIn,
    DiaryRead,
    DiarySummary,
    DiaryUpdate,
    DiaryWordIn,
    DiaryWordRead,
    IeltsScores,
    ModelNoteIn,
    ModelNoteRead,
)
from app.schemas.vocab import WordRegistration
from app.services import curriculum_service, vocab_service

EXCERPT_LENGTH = 80


class DiaryNotFoundError(AppError):
    def __init__(self) -> None:
        super().__init__(
            status.HTTP_404_NOT_FOUND, "DIARY_NOT_FOUND", "指定された日記が見つかりません"
        )


def overall_band(bands: list[int]) -> float:
    """IELTS rounding: the mean to the nearest half band, quarters rounding up."""
    return math.floor(sum(bands) / len(bands) * 2 + 0.5) / 2


def _scores(entry: DiaryEntry, scores: IeltsScores) -> None:
    entry.scores = [
        DiaryScore(criterion=name, band=score.band, comment=score.comment) for name, score in scores
    ]


def known_lessons(db: Session, corrections: list[DiaryCorrectionIn]) -> list[DiaryCorrectionIn]:
    """The corrections, with lesson ids that point nowhere dropped."""
    ids = {c.lesson_id for c in corrections if c.lesson_id is not None}
    known = set(curriculum_service.lesson_refs(db, ids))
    return [
        c
        if c.lesson_id is None or c.lesson_id in known
        else c.model_copy(update={"lesson_id": None})
        for c in corrections
    ]


def _corrections(db: Session, entry: DiaryEntry, corrections: list[DiaryCorrectionIn]) -> None:
    entry.corrections = [DiaryCorrection(**c.model_dump()) for c in known_lessons(db, corrections)]


def _model_notes(entry: DiaryEntry, notes: list[ModelNoteIn]) -> None:
    entry.model_notes = [DiaryModelNote(**n.model_dump()) for n in notes]


def _words(db: Session, entry: DiaryEntry, words: list[DiaryWordIn]) -> None:
    kept: dict[int, DiaryWord] = {}
    for word in words:
        item = vocab_service.register_word(
            db,
            WordRegistration(**word.model_dump(exclude={"role"})),
            source="diary",
            diary_id=entry.id,
            commit=False,
        )
        db.flush()
        kept.setdefault(item.id, DiaryWord(item=item, role=word.role, meaning_ja=word.meaning_ja))
    entry.words = list(kept.values())


def create(db: Session, data: DiaryIn, today: date) -> DiaryEntry:
    entry = DiaryEntry(
        written_on=data.written_on or today,
        original_text=data.original_text,
        corrected_text=data.corrected_text,
        model_text=data.model_text,
        model_translation=data.model_translation,
        comment=data.comment,
    )
    db.add(entry)
    _scores(entry, data.scores)
    _corrections(db, entry, data.corrections)
    _model_notes(entry, data.model_notes)
    db.flush()  # the id the words' example sentences point back to
    _words(db, entry, data.words)
    db.commit()
    return entry


def get(db: Session, diary_id: int) -> DiaryEntry:
    entry = db.get(DiaryEntry, diary_id)
    if entry is None:
        raise DiaryNotFoundError()
    return entry


def update_entry(db: Session, diary_id: int, data: DiaryUpdate) -> DiaryEntry:
    entry = get(db, diary_id)
    fields = data.model_dump(
        exclude_unset=True, exclude={"scores", "corrections", "model_notes", "words"}
    )
    for name, value in fields.items():
        if value is not None:
            setattr(entry, name, value)
    if data.scores is not None:
        entry.scores = []
        db.flush()
        _scores(entry, data.scores)
    if data.corrections is not None:
        _corrections(db, entry, data.corrections)
    if data.model_notes is not None:
        _model_notes(entry, data.model_notes)
    if data.words is not None:
        entry.words = []
        db.flush()
        _words(db, entry, data.words)
    db.commit()
    return entry


def delete(db: Session, diary_id: int) -> None:
    entry = get(db, diary_id)
    db.execute(update(VocabContext).where(VocabContext.diary_id == diary_id).values(diary_id=None))
    db.delete(entry)
    db.commit()


def list_entries(db: Session) -> list[DiaryEntry]:
    return list(
        db.scalars(select(DiaryEntry).order_by(DiaryEntry.written_on.desc(), DiaryEntry.id.desc()))
    )


def _ielts(entry: DiaryEntry) -> IeltsScores:
    by_name = {s.criterion: CriterionScore(band=s.band, comment=s.comment) for s in entry.scores}
    return IeltsScores(**{name: by_name[name] for name in IELTS_CRITERIA})


def _band(entry: DiaryEntry) -> float:
    return overall_band([s.band for s in entry.scores])


def read(entry: DiaryEntry) -> DiaryRead:
    db = object_session(entry)
    ids = {c.lesson_id for c in entry.corrections if c.lesson_id is not None}
    refs = curriculum_service.lesson_refs(db, ids) if db is not None else {}
    return DiaryRead(
        id=entry.id,
        written_on=entry.written_on,
        original_text=entry.original_text,
        corrected_text=entry.corrected_text,
        model_text=entry.model_text,
        model_translation=entry.model_translation,
        comment=entry.comment,
        scores=_ielts(entry),
        overall_band=_band(entry),
        corrections=[
            DiaryCorrectionRead(
                id=c.id,
                original=c.original,
                corrected=c.corrected,
                category=c.category,  # type: ignore[arg-type]
                explanation=c.explanation,
                lesson_id=c.lesson_id,
                lesson=refs.get(c.lesson_id) if c.lesson_id is not None else None,
            )
            for c in entry.corrections
        ],
        model_notes=[
            ModelNoteRead(id=n.id, corrected=n.corrected, model=n.model, explanation=n.explanation)
            for n in entry.model_notes
        ],
        words=[
            DiaryWordRead(
                vocab_id=w.item.id,
                role=w.role,  # type: ignore[arg-type]
                kind=w.item.kind,  # type: ignore[arg-type]
                headword=w.item.headword,
                meaning_ja=w.meaning_ja,
                cefr=w.item.cefr,
                ipa=w.item.ipa or None,
            )
            for w in entry.words
        ],
    )


def summary(entry: DiaryEntry) -> DiarySummary:
    text = " ".join(entry.corrected_text.split())
    excerpt = text if len(text) <= EXCERPT_LENGTH else text[: EXCERPT_LENGTH - 1] + "…"
    return DiarySummary(
        id=entry.id,
        written_on=entry.written_on,
        excerpt=excerpt,
        overall_band=_band(entry),
        word_count=len(entry.words),
        correction_count=len(entry.corrections),
    )
