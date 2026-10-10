import random
from datetime import UTC, date, datetime
from typing import get_args

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Expression, StudyItem, StudyLog
from app.schemas.study import (
    QuizItem,
    QuizType,
    ReviewRequest,
    ReviewResponse,
    ReviewResult,
    SessionRequest,
    SessionResponse,
    StudyOverview,
)
from app.services.srs import MasteryStatus, SrsState, apply_review, mastery_status, quality_from


def ensure_study_items(db: Session, today: date) -> list[StudyItem]:
    """Every expression is studied: create missing SRS rows, then return all of them."""
    missing = db.scalars(
        select(Expression).where(
            ~select(StudyItem.id).where(StudyItem.expression_id == Expression.id).exists()
        )
    ).all()
    for expression in missing:
        db.add(StudyItem(expression=expression, due_date=today))
    if missing:
        db.commit()
    return list(db.scalars(select(StudyItem).order_by(StudyItem.id)))


def status_of(item: StudyItem) -> MasteryStatus:
    return mastery_status(item.repetitions, item.interval_days)


def get_overview(db: Session, today: date) -> StudyOverview:
    items = ensure_study_items(db, today)
    counts = dict.fromkeys(get_args(MasteryStatus), 0)
    for item in items:
        counts[status_of(item)] += 1
    due = sum(1 for i in items if status_of(i) != "new" and i.due_date <= today)
    return StudyOverview(total=len(items), due_count=due, status_counts=counts)


MAX_DISTRACTORS = 3
_rng = random.Random()


def _priority(item: StudyItem, today: date) -> tuple[int, date, int]:
    # Reviews that are due come first, then new items, then reviews not due yet.
    status = status_of(item)
    if status == "new":
        bucket = 1
    elif item.due_date <= today:
        bucket = 0
    else:
        bucket = 2
    return bucket, item.due_date, item.id


def answer_of(item: StudyItem, quiz_type: QuizType) -> str:
    expression = item.expression
    return expression.english_text if quiz_type == "ja_to_en" else expression.entry.japanese_text


def _quiz_item(item: StudyItem, quiz_type: QuizType, all_items: list[StudyItem]) -> QuizItem:
    entry = item.expression.entry
    answer = answer_of(item, quiz_type)
    if quiz_type == "ja_to_en":
        prompt = entry.japanese_text
        # Every expression of the same entry is a valid answer, so none can be a distractor.
        own = {e.english_text for e in entry.expressions}
        pool = {
            i.expression.english_text
            for i in all_items
            if i.expression.entry_id != entry.id and i.expression.english_text not in own
        }
    else:
        prompt = item.expression.english_text
        pool = {
            i.expression.entry.japanese_text
            for i in all_items
            if i.expression.entry_id != entry.id and i.expression.entry.japanese_text != answer
        }
    distractors = _rng.sample(sorted(pool), min(MAX_DISTRACTORS, len(pool)))
    choices = [answer, *distractors]
    _rng.shuffle(choices)
    return QuizItem(
        study_item_id=item.id,
        expression_id=item.expression_id,
        entry_id=entry.id,
        quiz_type=quiz_type,
        status=status_of(item),
        prompt=prompt,
        choices=choices,
    )


def build_session(db: Session, request: SessionRequest, today: date) -> SessionResponse:
    items = ensure_study_items(db, today)
    candidates = [i for i in items if request.status in ("all", status_of(i))]
    candidates.sort(key=lambda i: _priority(i, today))
    return SessionResponse(
        items=[_quiz_item(i, request.quiz_type, items) for i in candidates[: request.limit]]
    )


class StudyItemNotFoundError(AppError):
    def __init__(self, study_item_id: int) -> None:
        super().__init__(
            status.HTTP_404_NOT_FOUND,
            "STUDY_ITEM_NOT_FOUND",
            "指定された学習項目が見つかりません",
            {"study_item_id": study_item_id},
        )


def review(db: Session, study_item_id: int, data: ReviewRequest, today: date) -> ReviewResponse:
    item = db.get(StudyItem, study_item_id)
    if item is None:
        raise StudyItemNotFoundError(study_item_id)
    answer = answer_of(item, data.quiz_type)
    result: ReviewResult
    if data.selected_answer is None:
        result = "skip"
    elif data.selected_answer == answer:
        result = "correct"
    else:
        result = "incorrect"

    state, due = apply_review(
        SrsState(item.interval_days, item.ease_factor, item.repetitions),
        quality_from(result, data.response_time_ms),
        today,
    )
    item.interval_days, item.ease_factor, item.repetitions = (
        state.interval_days,
        state.ease_factor,
        state.repetitions,
    )
    item.due_date = due
    item.last_reviewed_at = datetime.now(UTC).replace(tzinfo=None)
    item.logs.append(
        StudyLog(result=result, quiz_type=data.quiz_type, response_time_ms=data.response_time_ms)
    )
    db.commit()
    return ReviewResponse(
        study_item_id=item.id,
        result=result,
        correct_answer=answer,
        interval_days=item.interval_days,
        due_date=item.due_date,
        status=status_of(item),
    )
