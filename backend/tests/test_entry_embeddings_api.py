import numpy as np
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import EntryEmbedding
from app.services.embedding_service import decode_vector
from tests.fakes import FakeEmbedder

EXPRESSIONS = [{"english_text": "I'm tired.", "formality": "neutral", "source": "manual"}]


def _embedding(db: Session, entry_id: int) -> EntryEmbedding | None:
    return db.scalar(select(EntryEmbedding).where(EntryEmbedding.entry_id == entry_id))


def test_create_entry_stores_its_embedding(
    client: TestClient, db_session: Session, embedder: FakeEmbedder
) -> None:
    body = {"type": "word", "japanese_text": "疲れた", "expressions": EXPRESSIONS}
    entry_id = client.post("/api/entries", json=body).json()["id"]

    row = _embedding(db_session, entry_id)
    assert row is not None
    assert row.model == "fake-embedder"
    assert np.array_equal(decode_vector(row.vector), embedder.embed(["疲れた"])[0])


def test_patching_japanese_text_refreshes_embedding(
    client: TestClient, db_session: Session, embedder: FakeEmbedder
) -> None:
    body = {"type": "word", "japanese_text": "疲れた", "expressions": EXPRESSIONS}
    entry_id = client.post("/api/entries", json=body).json()["id"]

    client.patch(f"/api/entries/{entry_id}", json={"japanese_text": "もうヘトヘト"})

    row = _embedding(db_session, entry_id)
    assert row is not None
    db_session.refresh(row)
    assert np.array_equal(decode_vector(row.vector), embedder.embed(["もうヘトヘト"])[0])


def test_patching_only_note_does_not_reembed(client: TestClient, embedder: FakeEmbedder) -> None:
    body = {"type": "word", "japanese_text": "疲れた", "expressions": EXPRESSIONS}
    entry_id = client.post("/api/entries", json=body).json()["id"]
    embedder.calls.clear()

    client.patch(f"/api/entries/{entry_id}", json={"note": "仕事のあと"})

    assert embedder.calls == []
