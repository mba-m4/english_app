import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import StudyItem, StudyLog, VocabItem


def _word(db: Session) -> VocabItem:
    item = VocabItem(kind="word", headword="beat")
    db.add(item)
    db.commit()
    return item


def test_study_item_starts_new_and_due_today(db_session: Session) -> None:
    item = StudyItem(vocab_item=_word(db_session))
    db_session.add(item)
    db_session.commit()
    db_session.refresh(item)

    assert (item.interval_days, item.ease_factor, item.repetitions) == (0, 2.5, 0)
    assert item.due_date is not None
    assert item.last_reviewed_at is None


def test_one_study_item_per_word(db_session: Session) -> None:
    word = _word(db_session)
    db_session.add_all([StudyItem(vocab_item=word), StudyItem(vocab_item=word)])

    with pytest.raises(IntegrityError):
        db_session.commit()


def test_study_log_rejects_unknown_result(db_session: Session) -> None:
    item = StudyItem(vocab_item=_word(db_session))
    item.logs.append(StudyLog(result="maybe", quiz_type="ja_to_en"))
    db_session.add(item)

    with pytest.raises(IntegrityError):
        db_session.commit()


def test_deleting_the_word_cascades_to_study_item_and_logs(db_session: Session) -> None:
    item = StudyItem(vocab_item=_word(db_session))
    item.logs.append(StudyLog(result="correct", quiz_type="ja_to_en", response_time_ms=1200))
    db_session.add(item)
    db_session.commit()

    db_session.execute(delete(VocabItem))
    db_session.commit()

    assert db_session.scalar(select(func.count()).select_from(StudyItem)) == 0
    assert db_session.scalar(select(func.count()).select_from(StudyLog)) == 0
