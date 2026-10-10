import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Entry, EntryEmbedding, ExampleSentence, Expression, Tag, entry_tags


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


def test_tag_gets_default_color_and_links_to_entries(db_session: Session) -> None:
    tag = Tag(name="感情")
    entry = _make_entry()
    entry.tags.append(tag)
    db_session.add(entry)
    db_session.commit()
    db_session.refresh(tag)

    assert tag.color == "#2F6E58"
    assert tag.entries == [entry]


def test_tag_names_are_unique(db_session: Session) -> None:
    db_session.add_all([Tag(name="感情"), Tag(name="感情")])

    with pytest.raises(IntegrityError):
        db_session.commit()


def test_deleting_entry_or_tag_removes_their_links(db_session: Session) -> None:
    first, second = _make_entry(), _make_entry()
    tag = Tag(name="感情")
    first.tags.append(tag)
    second.tags.append(tag)
    db_session.add_all([first, second])
    db_session.commit()

    db_session.execute(delete(Entry).where(Entry.id == first.id))
    db_session.commit()
    assert db_session.scalar(select(func.count()).select_from(entry_tags)) == 1

    db_session.execute(delete(Tag))
    db_session.commit()
    assert db_session.scalar(select(func.count()).select_from(entry_tags)) == 0
    assert db_session.scalar(select(func.count()).select_from(Entry)) == 1
