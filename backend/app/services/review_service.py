"""Weekly reviews: one per week (Monday to Sunday), done on Sunday or caught up after."""

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import DiaryEntry, ExerciseAttempt, StudyLog, WeeklyReview
from app.schemas.review import ReviewIn, ReviewRead
from app.services.study_service import _local_date


def week_end(day: date) -> date:
    """The Sunday of the week the day is in."""
    return day + timedelta(days=6 - day.weekday())


def target_week(today: date) -> date:
    """The week a review done today is for: this week on Sunday, else the week before."""
    return today if today.weekday() == 6 else week_end(today) - timedelta(days=7)


def find(db: Session, week: date) -> WeeklyReview | None:
    return db.scalar(select(WeeklyReview).where(WeeklyReview.week_end == week))


def save(db: Session, data: ReviewIn, today: date) -> WeeklyReview:
    """Keep the review for its week; a second one that week replaces the first."""
    week = target_week(today)
    review = find(db, week) or WeeklyReview(week_end=week, reviewed_on=today, summary="")
    review.summary = data.summary
    review.focus = data.focus
    review.reviewed_on = today
    db.add(review)
    db.commit()
    return review


def recent(db: Session, limit: int) -> list[ReviewRead]:
    rows = db.scalars(select(WeeklyReview).order_by(WeeklyReview.week_end.desc()).limit(limit))
    return [ReviewRead.model_validate(r) for r in rows]


def studied_in(db: Session, week: date) -> bool:
    """Whether anything was studied in the week ending on that Sunday."""
    start = week - timedelta(days=6)
    attempted = db.scalar(
        select(ExerciseAttempt.id).where(ExerciseAttempt.answered_on.between(start, week)).limit(1)
    )
    wrote = db.scalar(
        select(DiaryEntry.id).where(DiaryEntry.written_on.between(start, week)).limit(1)
    )
    if attempted is not None or wrote is not None:
        return True
    # Word reviews are kept with the clock time, so compare their local dates.
    return any(start <= _local_date(at) <= week for at in db.scalars(select(StudyLog.answered_at)))
