import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Entry,
    Expression,
    Tag,
    VocabItem,
    VocabMeaning,
    VocabOccurrence,
    vocab_tags,
)


def _make_expression(db: Session) -> Expression:
    expression = Expression(english_text="I'm exhausted.", formality="neutral", source="ai")
    db.add(Entry(type="phrase", japanese_text="疲れた", expressions=[expression]))
    db.commit()
    return expression


def test_vocab_item_gets_defaults_and_holds_meanings(db_session: Session) -> None:
    item = VocabItem(
        kind="word",
        headword="exhausted",
        cefr="B1",
        meanings=[VocabMeaning(meaning_ja="疲れ切った", part_of_speech="adjective")],
    )
    db_session.add(item)
    db_session.commit()
    db_session.refresh(item)

    assert item.user_id == 1
    assert item.created_at is not None
    assert [m.meaning_ja for m in item.meanings] == ["疲れ切った"]


def test_cefr_may_be_left_undetermined(db_session: Session) -> None:
    db_session.add(VocabItem(kind="word", headword="tire"))
    db_session.commit()


def test_rejects_unknown_kind_and_cefr(db_session: Session) -> None:
    db_session.add(VocabItem(kind="phrase", headword="x"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    db_session.add(VocabItem(kind="word", headword="x", cefr="D1"))
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_same_headword_registers_once_per_kind(db_session: Session) -> None:
    db_session.add(VocabItem(kind="word", headword="beat"))
    db_session.add(VocabItem(kind="idiom", headword="beat"))
    db_session.commit()

    db_session.add(VocabItem(kind="word", headword="beat"))
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_same_meaning_is_stored_once_per_item(db_session: Session) -> None:
    item = VocabItem(kind="word", headword="beat", meanings=[VocabMeaning(meaning_ja="疲れ切った")])
    db_session.add(item)
    db_session.commit()

    item.meanings.append(VocabMeaning(meaning_ja="疲れ切った"))
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_occurrence_links_an_item_to_the_phrase_it_came_from(db_session: Session) -> None:
    expression = _make_expression(db_session)
    meaning = VocabMeaning(meaning_ja="疲れ切った")
    item = VocabItem(kind="word", headword="exhausted", meanings=[meaning])
    item.occurrences = [VocabOccurrence(expression=expression, meaning=meaning)]
    db_session.add(item)
    db_session.commit()

    assert item.occurrences[0].expression.english_text == "I'm exhausted."


def test_deleting_the_phrase_drops_its_occurrences_but_keeps_the_word(
    db_session: Session,
) -> None:
    expression = _make_expression(db_session)
    item = VocabItem(kind="word", headword="exhausted")
    item.occurrences = [VocabOccurrence(expression=expression)]
    db_session.add(item)
    db_session.commit()

    db_session.execute(delete(Entry))
    db_session.commit()

    assert db_session.scalar(select(func.count()).select_from(VocabOccurrence)) == 0
    assert db_session.scalar(select(func.count()).select_from(VocabItem)) == 1


def test_deleting_a_meaning_keeps_the_occurrence(db_session: Session) -> None:
    expression = _make_expression(db_session)
    meaning = VocabMeaning(meaning_ja="疲れ切った")
    item = VocabItem(kind="word", headword="exhausted", meanings=[meaning])
    item.occurrences = [VocabOccurrence(expression=expression, meaning=meaning)]
    db_session.add(item)
    db_session.commit()

    db_session.execute(delete(VocabMeaning))
    db_session.commit()
    db_session.expire_all()

    occurrence = db_session.scalars(select(VocabOccurrence)).one()
    assert occurrence.meaning_id is None


def test_deleting_an_item_cascades_at_db_level(db_session: Session) -> None:
    expression = _make_expression(db_session)
    tag = Tag(name="日常")
    meaning = VocabMeaning(meaning_ja="疲れ切った")
    item = VocabItem(kind="word", headword="exhausted", meanings=[meaning], tags=[tag])
    item.occurrences = [VocabOccurrence(expression=expression, meaning=meaning)]
    db_session.add(item)
    db_session.commit()

    db_session.execute(delete(VocabItem))
    db_session.commit()

    for table in (VocabMeaning, VocabOccurrence):
        assert db_session.scalar(select(func.count()).select_from(table)) == 0
    assert db_session.scalar(select(func.count()).select_from(vocab_tags)) == 0
    assert db_session.scalar(select(func.count()).select_from(Tag)) == 1
