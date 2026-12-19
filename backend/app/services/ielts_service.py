"""The IELTS course: lessons and prompts from Claude, essays written here and graded by Claude."""

import re
from datetime import UTC, datetime

from fastapi import status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import IeltsEssay, IeltsEssayWord, IeltsLesson, IeltsPrompt, VocabContext
from app.schemas.diary import DiaryCorrectionRead, DiaryWordIn, DiaryWordRead, ModelNoteRead
from app.schemas.ielts import (
    EssayFeedbackIn,
    EssayFeedbackRead,
    EssayIn,
    EssayRead,
    EssayStatus,
    EssaySummary,
    IeltsPart,
    LessonIn,
    LessonRead,
    LessonSummary,
    LessonUpdate,
    PromptIn,
    PromptRead,
    WritingPart,
)
from app.schemas.vocab import WordRegistration
from app.services import vocab_service
from app.services.diary_service import overall_band

# Words as IELTS counts them: "don't", "well-known" and "2026" are one word each.
_WORD = re.compile(r"[A-Za-z0-9]+(?:['’\-][A-Za-z0-9]+)*")


def word_count(text: str) -> int:
    return len(_WORD.findall(text))


class NotFoundError(AppError):
    def __init__(self, what: str) -> None:
        super().__init__(
            status.HTTP_404_NOT_FOUND, "IELTS_NOT_FOUND", f"指定された{what}が見つかりません"
        )


# Lessons


def _lesson(db: Session, lesson_id: int) -> IeltsLesson:
    lesson = db.get(IeltsLesson, lesson_id)
    if lesson is None:
        raise NotFoundError("講義")
    return lesson


def list_lessons(db: Session, part: IeltsPart | None) -> list[LessonSummary]:
    query = select(IeltsLesson).order_by(IeltsLesson.id)
    if part is not None:
        query = query.where(IeltsLesson.part == part)
    return [LessonSummary.model_validate(row, from_attributes=True) for row in db.scalars(query)]


def get_lesson(db: Session, lesson_id: int) -> LessonRead:
    return LessonRead.model_validate(_lesson(db, lesson_id), from_attributes=True)


def create_lesson(db: Session, data: LessonIn) -> LessonRead:
    lesson = IeltsLesson(**data.model_dump())
    db.add(lesson)
    db.commit()
    return get_lesson(db, lesson.id)


def update_lesson(db: Session, lesson_id: int, data: LessonUpdate) -> LessonRead:
    lesson = _lesson(db, lesson_id)
    for name, value in data.model_dump(exclude_none=True).items():
        setattr(lesson, name, value)
    db.commit()
    return get_lesson(db, lesson_id)


def delete_lesson(db: Session, lesson_id: int) -> None:
    db.delete(_lesson(db, lesson_id))
    db.commit()


# Prompts


def list_prompts(db: Session, part: WritingPart | None) -> list[PromptRead]:
    counts = (
        select(IeltsEssay.prompt_id, func.count().label("n"))
        .group_by(IeltsEssay.prompt_id)
        .subquery()
    )
    query = (
        select(IeltsPrompt, func.coalesce(counts.c.n, 0))
        .outerjoin(counts, counts.c.prompt_id == IeltsPrompt.id)
        .order_by(IeltsPrompt.id.desc())
    )
    if part is not None:
        query = query.where(IeltsPrompt.part == part)
    return [
        PromptRead(
            id=p.id,
            part=p.part,
            essay_type=p.essay_type,
            prompt=p.prompt,
            created_at=p.created_at,
            essay_count=n,
        )
        for p, n in db.execute(query)
    ]


def add_prompts(db: Session, prompts: list[PromptIn]) -> list[PromptRead]:
    rows = [IeltsPrompt(**p.model_dump()) for p in prompts]
    db.add_all(rows)
    db.commit()
    ids = {row.id for row in rows}
    return [p for p in list_prompts(db, None) if p.id in ids]


def delete_prompt(db: Session, prompt_id: int) -> None:
    prompt = db.get(IeltsPrompt, prompt_id)
    if prompt is None:
        raise NotFoundError("お題")
    db.delete(prompt)
    db.commit()


# Essays


def _essay(db: Session, essay_id: int) -> IeltsEssay:
    essay = db.get(IeltsEssay, essay_id)
    if essay is None:
        raise NotFoundError("エッセイ")
    return essay


def _feedback(essay: IeltsEssay) -> EssayFeedbackRead | None:
    if essay.feedback is None:
        return None
    data = EssayFeedbackIn.model_validate_json(essay.feedback)
    return EssayFeedbackRead(
        **data.model_dump(exclude={"corrections", "model_notes", "words"}),
        overall_band=overall_band([score.band for _, score in data.scores]),
        corrections=[
            DiaryCorrectionRead(id=i + 1, **c.model_dump()) for i, c in enumerate(data.corrections)
        ],
        model_notes=[
            ModelNoteRead(id=i + 1, **n.model_dump()) for i, n in enumerate(data.model_notes)
        ],
    )


def read_essay(essay: IeltsEssay) -> EssayRead:
    return EssayRead(
        id=essay.id,
        part=essay.part,  # type: ignore[arg-type]
        prompt_id=essay.prompt_id,
        prompt=essay.prompt,
        text=essay.text,
        word_count=word_count(essay.text),
        seconds_spent=essay.seconds_spent,
        submitted_at=essay.submitted_at,
        graded_at=essay.graded_at,
        feedback=_feedback(essay),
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
            for w in essay.words
        ],
    )


def get_essay(db: Session, essay_id: int) -> EssayRead:
    return read_essay(_essay(db, essay_id))


def submit_essay(db: Session, data: EssayIn) -> EssayRead:
    prompt = db.get(IeltsPrompt, data.prompt_id)
    if prompt is None:
        raise NotFoundError("お題")
    essay = IeltsEssay(
        prompt_id=prompt.id,
        part=prompt.part,
        prompt=prompt.prompt,
        text=data.text.strip(),
        seconds_spent=data.seconds_spent,
    )
    db.add(essay)
    db.commit()
    return get_essay(db, essay.id)


def list_essays(db: Session, state: EssayStatus | None) -> list[EssaySummary]:
    query = select(IeltsEssay).order_by(IeltsEssay.id.desc())
    if state == "submitted":
        query = query.where(IeltsEssay.feedback.is_(None))
    elif state == "graded":
        query = query.where(IeltsEssay.feedback.is_not(None))
    summaries = []
    for essay in db.scalars(query):
        feedback = _feedback(essay)
        summaries.append(
            EssaySummary(
                id=essay.id,
                part=essay.part,  # type: ignore[arg-type]
                prompt=essay.prompt,
                word_count=word_count(essay.text),
                submitted_at=essay.submitted_at,
                overall_band=feedback.overall_band if feedback else None,
            )
        )
    return summaries


def _words(db: Session, essay: IeltsEssay, words: list[DiaryWordIn]) -> None:
    essay.words = []
    db.flush()
    kept: dict[int, IeltsEssayWord] = {}
    for word in words:
        item = vocab_service.register_word(
            db,
            WordRegistration(**word.model_dump(exclude={"role"})),
            source="essay",
            essay_id=essay.id,
            commit=False,
        )
        db.flush()
        kept.setdefault(
            item.id, IeltsEssayWord(item=item, role=word.role, meaning_ja=word.meaning_ja)
        )
    essay.words = list(kept.values())


def grade_essay(db: Session, essay_id: int, data: EssayFeedbackIn) -> EssayRead:
    """Keep Claude's grading (it replaces any earlier one); the words join the word book."""
    essay = _essay(db, essay_id)
    essay.feedback = data.model_dump_json(exclude={"words"})
    essay.graded_at = datetime.now(UTC).replace(tzinfo=None)
    _words(db, essay, data.words)
    db.commit()
    return get_essay(db, essay_id)


def delete_essay(db: Session, essay_id: int) -> None:
    essay = _essay(db, essay_id)
    db.execute(update(VocabContext).where(VocabContext.essay_id == essay_id).values(essay_id=None))
    db.delete(essay)
    db.commit()
