from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from typing import Any, Protocol

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.models import Entry, EntryEmbedding

Vector = np.ndarray[Any, np.dtype[np.float32]]


class Embedder(Protocol):
    model_name: str

    def embed(self, texts: list[str]) -> Sequence[Vector]: ...


class FastEmbedEmbedder:
    """Local ONNX embedding model; loaded (and downloaded on first use) lazily."""

    def __init__(self, model_name: str, cache_dir: str) -> None:
        self.model_name = model_name
        self._cache_dir = cache_dir
        self._model: Any = None

    def embed(self, texts: list[str]) -> list[Vector]:
        if self._model is None:
            from fastembed import TextEmbedding

            self._model = TextEmbedding(self.model_name, cache_dir=self._cache_dir)
        return [np.asarray(v, dtype=np.float32) for v in self._model.embed(texts)]


@cache
def get_embedder() -> Embedder:
    return FastEmbedEmbedder(settings.embedding_model, settings.embedding_cache_dir)


@dataclass(frozen=True)
class SimilarEntry:
    entry_id: int
    japanese_text: str
    similarity: float


def encode_vector(vector: Vector) -> bytes:
    return np.asarray(vector, dtype=np.float32).tobytes()


def decode_vector(data: bytes) -> Vector:
    return np.frombuffer(data, dtype=np.float32)


def embed_entries(db: Session, embedder: Embedder, entries: Sequence[Entry]) -> None:
    """(Re)compute embeddings for the given entries. Caller commits."""
    if not entries:
        return
    vectors = embedder.embed([e.japanese_text for e in entries])
    for entry, vector in zip(entries, vectors, strict=True):
        if entry.embedding is None:
            entry.embedding = EntryEmbedding(vector=b"", model="")
        entry.embedding.vector = encode_vector(vector)
        entry.embedding.model = embedder.model_name


def _cosine(a: Vector, b: Vector) -> float:
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    return float(a @ b) / denom if denom else 0.0


def find_similar(
    db: Session,
    embedder: Embedder,
    text: str,
    *,
    min_similarity: float,
    max_similarity: float | None = None,
    exclude_entry_id: int | None = None,
    limit: int = 5,
) -> list[SimilarEntry]:
    """Entries whose similarity to `text` is in [min_similarity, max_similarity).

    A linear scan is enough for a personal dictionary of a few thousand entries.
    Missing or other-model embeddings are backfilled on the way.
    """
    entries = db.scalars(select(Entry).options(selectinload(Entry.embedding))).all()
    stale = [e for e in entries if e.embedding is None or e.embedding.model != embedder.model_name]
    if stale:
        embed_entries(db, embedder, stale)
        db.commit()

    [query] = embedder.embed([text])
    results = []
    for entry in entries:
        if entry.id == exclude_entry_id or entry.embedding is None:
            continue
        similarity = round(_cosine(query, decode_vector(entry.embedding.vector)), 3)
        if similarity >= min_similarity and (max_similarity is None or similarity < max_similarity):
            results.append(SimilarEntry(entry.id, entry.japanese_text, similarity))
    results.sort(key=lambda r: r.similarity, reverse=True)
    return results[:limit]
