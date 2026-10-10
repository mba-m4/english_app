from datetime import date
from typing import get_args

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Expression, StudyItem
from app.schemas.study import StudyOverview
from app.services.srs import MasteryStatus, mastery_status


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
