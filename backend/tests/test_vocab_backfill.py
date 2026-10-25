from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Entry, Expression, Tag, VocabItem, VocabOccurrence
from app.services.vocab_service import backfill_from_entries


def _old_entry(db: Session, japanese: str, english: str, tags: list[Tag] | None = None) -> None:
    # Saved before the word book existed: no vocab rows.
    db.add(
        Entry(
            type="phrase",
            japanese_text=japanese,
            tags=tags or [],
            expressions=[Expression(english_text=english, formality="neutral", source="ai")],
        )
    )
    db.commit()


def test_backfill_registers_the_words_of_existing_phrases(db_session: Session) -> None:
    daily = Tag(name="日常")
    _old_entry(db_session, "おなかすいた", "I'm hungry.", [daily])
    _old_entry(db_session, "眠い", "I'm sleepy.")

    added = backfill_from_entries(db_session)

    items = {i.headword: i for i in db_session.scalars(select(VocabItem))}
    assert set(items) == {"I", "be", "hungry", "sleepy"}
    assert added == 4
    assert items["hungry"].cefr is None
    assert [t.name for t in items["hungry"].tags] == ["日常"]
    assert len(items["be"].occurrences) == 2


def test_backfill_is_safe_to_run_again(client: TestClient, db_session: Session) -> None:
    _old_entry(db_session, "おなかすいた", "I'm hungry.")
    client.post(
        "/api/entries",
        json={
            "type": "phrase",
            "japanese_text": "眠い",
            "expressions": [
                {"english_text": "I'm sleepy.", "formality": "neutral", "source": "ai"}
            ],
        },
    )

    backfill_from_entries(db_session)
    assert backfill_from_entries(db_session) == 0

    assert db_session.scalar(select(func.count()).select_from(VocabItem)) == 4
    assert db_session.scalar(select(func.count()).select_from(VocabOccurrence)) == 6
