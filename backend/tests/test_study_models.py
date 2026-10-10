import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Entry, Expression, StudyItem, StudyLog


def _expression(db: Session) -> Expression:
    expression = Expression(english_text="I'm beat.", formality="slang", source="ai")
    db.add(Entry(type="phrase", japanese_text="疲れた", expressions=[expression]))
    db.commit()
    return expression


def test_study_item_starts_new_and_due_today(db_session: Session) -> None:
    item = StudyItem(expression=_expression(db_session))
    db_session.add(item)
    db_session.commit()
    db_session.refresh(item)

    assert (item.interval_days, item.ease_factor, item.repetitions) == (0, 2.5, 0)
    assert item.due_date is not None
    assert item.last_reviewed_at is None


def test_one_study_item_per_expression(db_session: Session) -> None:
    expression = _expression(db_session)
    db_session.add_all([StudyItem(expression=expression), StudyItem(expression=expression)])

    with pytest.raises(IntegrityError):
        db_session.commit()


def test_study_log_rejects_unknown_result(db_session: Session) -> None:
    item = StudyItem(expression=_expression(db_session))
    item.logs.append(StudyLog(result="maybe", quiz_type="ja_to_en"))
    db_session.add(item)

    with pytest.raises(IntegrityError):
        db_session.commit()


def test_deleting_expression_cascades_to_study_item_and_logs(db_session: Session) -> None:
    item = StudyItem(expression=_expression(db_session))
    item.logs.append(StudyLog(result="correct", quiz_type="ja_to_en", response_time_ms=1200))
    db_session.add(item)
    db_session.commit()

    db_session.execute(delete(Expression))
    db_session.commit()

    assert db_session.scalar(select(func.count()).select_from(StudyItem)) == 0
    assert db_session.scalar(select(func.count()).select_from(StudyLog)) == 0
