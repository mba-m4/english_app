import pytest
from fastapi.testclient import TestClient

from app.api.ai import get_anthropic_client
from app.main import app
from tests.fakes import (
    SUGGESTED_EXPRESSIONS,
    FakeAnthropic,
    FakeEmbedder,
    tool_use_response,
    unit_at,
)

EXPRESSIONS = [{"english_text": "x", "formality": "neutral", "source": "manual"}]


@pytest.fixture
def entries(client: TestClient, embedder: FakeEmbedder) -> dict[str, int]:
    embedder.vectors.update(
        {
            "疲れた": [1.0, 0.0],
            "疲れたー": unit_at(0.95),
            "もうヘトヘト": unit_at(0.70),
            "明日雨らしい": unit_at(0.20),
        }
    )
    ids = {}
    for text in ("疲れた", "もうヘトヘト", "明日雨らしい"):
        body = {"type": "phrase", "japanese_text": text, "expressions": EXPRESSIONS}
        ids[text] = client.post("/api/entries", json=body).json()["id"]
    return ids


def test_duplicates_endpoint_returns_only_near_identical_entries(
    client: TestClient, entries: dict[str, int]
) -> None:
    response = client.post("/api/entries/duplicates", json={"japanese_text": "疲れたー"})

    assert response.status_code == 200
    assert response.json() == {
        "duplicate_candidates": [
            {"entry_id": entries["疲れた"], "japanese_text": "疲れた", "similarity": 0.95}
        ]
    }


def test_suggest_includes_duplicate_candidates(client: TestClient, entries: dict[str, int]) -> None:
    fake = FakeAnthropic(tool_use_response({"expressions": SUGGESTED_EXPRESSIONS}))
    app.dependency_overrides[get_anthropic_client] = lambda: fake

    body = client.post("/api/ai/suggest", json={"japanese_text": "疲れたー"}).json()

    assert [c["entry_id"] for c in body["duplicate_candidates"]] == [entries["疲れた"]]


def test_entry_detail_lists_similar_entries_excluding_itself(
    client: TestClient, entries: dict[str, int]
) -> None:
    body = client.get(f"/api/entries/{entries['疲れた']}").json()

    assert body["similar_entries"] == [
        {"entry_id": entries["もうヘトヘト"], "japanese_text": "もうヘトヘト", "similarity": 0.7}
    ]


def test_duplicates_require_lexical_overlap_too(client: TestClient, embedder: FakeEmbedder) -> None:
    # The embedding model rates some unrelated hiragana phrases as near-identical.
    embedder.vectors.update({"おなかすいた": [1.0, 0.0], "イライラする": unit_at(0.95)})
    body = {"type": "phrase", "japanese_text": "おなかすいた", "expressions": EXPRESSIONS}
    client.post("/api/entries", json=body)

    response = client.post("/api/entries/duplicates", json={"japanese_text": "イライラする"})

    assert response.json() == {"duplicate_candidates": []}
