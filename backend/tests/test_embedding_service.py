import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Entry, EntryEmbedding, Expression
from app.services.embedding_service import decode_vector, encode_vector, find_similar
from tests.fakes import FakeEmbedder, unit_at


def _add_entry(db: Session, text: str) -> Entry:
    entry = Entry(
        type="phrase",
        japanese_text=text,
        expressions=[Expression(english_text="x", formality="neutral", source="manual")],
    )
    db.add(entry)
    db.commit()
    return entry


def test_vector_roundtrip() -> None:
    vector = np.array([0.5, -1.25, 3.0], dtype=np.float32)

    assert np.array_equal(decode_vector(encode_vector(vector)), vector)


def test_find_similar_filters_by_range_and_sorts_by_similarity(db_session: Session) -> None:
    embedder = FakeEmbedder(
        {
            "query": [1.0, 0.0],
            "dup": unit_at(0.95),
            "close": unit_at(0.80),
            "related": unit_at(0.60),
            "unrelated": unit_at(0.10),
        }
    )
    ids = {t: _add_entry(db_session, t).id for t in ("unrelated", "related", "dup", "close")}

    similar = find_similar(db_session, embedder, "query", min_similarity=0.55)
    assert [(s.entry_id, s.japanese_text) for s in similar] == [
        (ids["dup"], "dup"),
        (ids["close"], "close"),
        (ids["related"], "related"),
    ]
    assert similar[0].similarity == 0.95

    below_dup = find_similar(db_session, embedder, "query", min_similarity=0.55, max_similarity=0.9)
    assert [s.japanese_text for s in below_dup] == ["close", "related"]


def test_find_similar_excludes_the_given_entry(db_session: Session) -> None:
    embedder = FakeEmbedder({"query": [1.0, 0.0], "same": [1.0, 0.0]})
    same = _add_entry(db_session, "same")

    assert (
        find_similar(db_session, embedder, "query", min_similarity=0.5, exclude_entry_id=same.id)
        == []
    )


def test_find_similar_backfills_missing_or_outdated_embeddings(db_session: Session) -> None:
    embedder = FakeEmbedder()
    missing = _add_entry(db_session, "埋め込みなし")
    outdated = _add_entry(db_session, "古いモデル")
    outdated.embedding = EntryEmbedding(vector=b"\x00" * 8, model="old-model")
    db_session.commit()

    find_similar(db_session, embedder, "query", min_similarity=0.5)

    rows = db_session.scalars(select(EntryEmbedding).order_by(EntryEmbedding.entry_id)).all()
    assert [(r.entry_id, r.model) for r in rows] == [
        (missing.id, "fake-embedder"),
        (outdated.id, "fake-embedder"),
    ]
    assert np.array_equal(decode_vector(rows[0].vector), embedder.embed(["埋め込みなし"])[0])
