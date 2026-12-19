"""The IELTS course: prompts from Claude, essays written here and graded by Claude."""

import re
from datetime import UTC, date, datetime

from fastapi import status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, object_session

from app.core.errors import AppError
from app.data.curriculum import IELTS_TOPICS
from app.models import IeltsEssay, IeltsEssayWord, IeltsPrompt, Tag, VocabContext, VocabItem
from app.schemas.diary import DiaryCorrectionRead, DiaryWordIn, DiaryWordRead, ModelNoteRead
from app.schemas.ielts import (
    EssayFeedbackIn,
    EssayFeedbackRead,
    EssayIn,
    EssayRead,
    EssayStatus,
    EssaySummary,
    PromptIn,
    PromptRead,
    TopicRead,
    TopicWord,
    WritingPart,
)
from app.schemas.vocab import WordRegistration
from app.services import curriculum_service, study_service, vocab_service
from app.services.diary_service import known_lessons, overall_band

# Words as IELTS counts them: "don't", "well-known" and "2026" are one word each.
_WORD = re.compile(r"[A-Za-z0-9]+(?:['’\-][A-Za-z0-9]+)*")


def word_count(text: str) -> int:
    return len(_WORD.findall(text))


class NotFoundError(AppError):
    def __init__(self, what: str) -> None:
        super().__init__(
            status.HTTP_404_NOT_FOUND, "IELTS_NOT_FOUND", f"指定された{what}が見つかりません"
        )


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
    db = object_session(essay)
    ids = {c.lesson_id for c in data.corrections if c.lesson_id is not None}
    refs = curriculum_service.lesson_refs(db, ids) if db is not None else {}
    return EssayFeedbackRead(
        **data.model_dump(exclude={"corrections", "model_notes", "words"}),
        overall_band=overall_band([score.band for _, score in data.scores]),
        corrections=[
            DiaryCorrectionRead(
                id=i + 1,
                **c.model_dump(),
                lesson=refs.get(c.lesson_id) if c.lesson_id is not None else None,
            )
            for i, c in enumerate(data.corrections)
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


def submit_essay(db: Session, data: EssayIn, today: date) -> EssayRead:
    prompt = db.get(IeltsPrompt, data.prompt_id)
    if prompt is None:
        raise NotFoundError("お題")
    essay = IeltsEssay(
        prompt_id=prompt.id,
        part=prompt.part,
        prompt=prompt.prompt,
        text=data.text.strip(),
        seconds_spent=data.seconds_spent,
        submitted_on=today,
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
    checked = data.model_copy(update={"corrections": known_lessons(db, data.corrections)})
    essay.feedback = checked.model_dump_json(exclude={"words"})
    essay.graded_at = datetime.now(UTC).replace(tzinfo=None)
    _words(db, essay, data.words)
    db.commit()
    return get_essay(db, essay_id)


def delete_essay(db: Session, essay_id: int) -> None:
    essay = _essay(db, essay_id)
    db.execute(update(VocabContext).where(VocabContext.essay_id == essay_id).values(essay_id=None))
    db.delete(essay)
    db.commit()


# Topic vocabulary


def topic_tags(db: Session) -> list[Tag]:
    """The IELTS topics in order, created as tags (kind "ielts") on first use."""
    tags = list(db.scalars(select(Tag).where(Tag.kind == "ielts").order_by(Tag.id)))
    if tags:
        return tags
    taken = set(db.scalars(select(Tag.name)))
    for name, _ in IELTS_TOPICS:
        db.add(Tag(name=name if name not in taken else f"{name}（IELTS）", kind="ielts"))
    db.commit()
    return list(db.scalars(select(Tag).where(Tag.kind == "ielts").order_by(Tag.id)))


def topics(db: Session, today: date) -> list[TopicRead]:
    tags = topic_tags(db)
    new_words = {
        item.vocab_item_id
        for item in study_service.ensure_study_items(db, today)
        if study_service.status_of(item, today) == "new"
    }
    english = dict(IELTS_TOPICS)
    read = []
    for tag in tags:
        words = list(
            db.scalars(
                select(VocabItem).where(VocabItem.tags.any(Tag.id == tag.id)).order_by(VocabItem.id)
            )
        )
        read.append(
            TopicRead(
                id=tag.id,
                name=tag.name,
                english=english.get(tag.name.removesuffix("（IELTS）"), ""),
                count=len(words),
                new_count=sum(1 for v in words if v.id in new_words),
                words=[
                    TopicWord(id=v.id, kind=v.kind, headword=v.headword)  # type: ignore[arg-type]
                    for v in words
                ],
            )
        )
    return read


def add_topic_words(db: Session, topic_id: int, words: list[WordRegistration]) -> list[TopicWord]:
    """Register the words (a known one gets the new sentence) and put them in the topic."""
    tag = db.get(Tag, topic_id)
    if tag is None or tag.kind != "ielts":
        raise NotFoundError("話題")
    added = []
    for word in words:
        item = vocab_service.register_word(db, word, source="mcp", commit=False)
        db.flush()
        if tag not in item.tags:
            item.tags.append(tag)
        added.append(TopicWord(id=item.id, kind=item.kind, headword=item.headword))  # type: ignore[arg-type]
    db.commit()
    return added
