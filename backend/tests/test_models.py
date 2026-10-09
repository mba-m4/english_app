from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import Entry, EntryEmbedding, ExampleSentence, Expression


def _make_entry() -> Entry:
    return Entry(
        type="phrase",
        japanese_text="あいつマジむかつくんだよねー",
        expressions=[
            Expression(
                english_text="He's getting on my nerves.",
                formality="casual",
                source="manual",
                example_sentences=[
                    ExampleSentence(
                        english_sentence="That guy is really getting on my nerves lately.",
                        japanese_translation="あいつ最近マジでむかつくんだよね",
                    )
                ],
            )
        ],
    )


def test_entry_gets_defaults_on_insert(db_session: Session) -> None:
    entry = _make_entry()
    db_session.add(entry)
    db_session.commit()
    db_session.refresh(entry)

    assert entry.id is not None
    assert entry.user_id == 1
    assert entry.created_at is not None
    assert entry.updated_at is not None


def test_deleting_entry_cascades_at_db_level(db_session: Session) -> None:
    entry = _make_entry()
    db_session.add(entry)
    db_session.commit()

    # bypass ORM cascade to prove the DB-level ON DELETE CASCADE works
    db_session.execute(delete(Entry))
    db_session.commit()

    assert db_session.scalar(select(func.count()).select_from(Expression)) == 0
    assert db_session.scalar(select(func.count()).select_from(ExampleSentence)) == 0


def test_deleting_entry_cascades_to_its_embedding(db_session: Session) -> None:
    entry = _make_entry()
    entry.embedding = EntryEmbedding(vector=b"\x00" * 8, model="test-model")
    db_session.add(entry)
    db_session.commit()

    db_session.execute(delete(Entry))
    db_session.commit()

    assert db_session.scalar(select(func.count()).select_from(EntryEmbedding)) == 0
