import pytest
from fastapi.testclient import TestClient

from app.api.ai import get_llm_factory
from app.main import app
from tests.fakes import (
    SUGGESTED_EXPRESSIONS,
    FakeAnthropic,
    FakeEmbedder,
    FixedLlmFactory,
    claude,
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
            "もう疲れた": unit_at(0.70),
            "明日雨らしい": unit_at(0.20),
        }
    )
    ids = {}
    for text in ("疲れた", "もう疲れた", "明日雨らしい"):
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
    app.dependency_overrides[get_llm_factory] = lambda: FixedLlmFactory(claude(fake))

    body = client.post("/api/ai/suggest", json={"text": "疲れたー"}).json()

    assert [c["entry_id"] for c in body["duplicate_candidates"]] == [entries["疲れた"]]


def test_entry_detail_lists_similar_entries_excluding_itself(
    client: TestClient, entries: dict[str, int]
) -> None:
    body = client.get(f"/api/entries/{entries['疲れた']}").json()

    assert body["similar_entries"] == [
        {"entry_id": entries["もう疲れた"], "japanese_text": "もう疲れた", "similarity": 0.7}
    ]


def test_duplicates_require_lexical_overlap_too(client: TestClient, embedder: FakeEmbedder) -> None:
    # The embedding model rates some unrelated hiragana phrases as near-identical.
    embedder.vectors.update({"おなかすいた": [1.0, 0.0], "イライラする": unit_at(0.95)})
    body = {"type": "phrase", "japanese_text": "おなかすいた", "expressions": EXPRESSIONS}
    client.post("/api/entries", json=body)

    response = client.post("/api/entries/duplicates", json={"japanese_text": "イライラする"})

    assert response.json() == {"duplicate_candidates": []}


def test_similar_entries_need_shared_characters_when_one_side_is_kana_only(
    client: TestClient, embedder: FakeEmbedder
) -> None:
    # The model scores short kana-only phrases alike regardless of meaning
    # (ねむい/きつい ~0.97, 疲れた/たのしい above 疲れた/へとへと), so for them
    # only lexical overlap is trusted.
    embedder.vectors.update(
        {
            "イライラする": [1.0, 0.0],
            "いらいらしてる": unit_at(0.90),
            "おなかすいた": unit_at(0.94),
            "腹が立つ": unit_at(0.80),
            "ちょっと待って": unit_at(0.70),
        }
    )
    ids = {}
    for text in ("イライラする", "いらいらしてる", "おなかすいた", "腹が立つ", "ちょっと待って"):
        body = {"type": "phrase", "japanese_text": text, "expressions": EXPRESSIONS}
        ids[text] = client.post("/api/entries", json=body).json()["id"]

    similar = client.get(f"/api/entries/{ids['イライラする']}").json()["similar_entries"]

    assert [s["japanese_text"] for s in similar] == ["いらいらしてる"]


def test_similar_entries_keep_kana_spelling_of_a_kanji_phrase(
    client: TestClient, embedder: FakeEmbedder
) -> None:
    embedder.vectors.update({"まって": [1.0, 0.0], "ちょっと待って": unit_at(0.89)})
    ids = {}
    for text in ("まって", "ちょっと待って"):
        body = {"type": "phrase", "japanese_text": text, "expressions": EXPRESSIONS}
        ids[text] = client.post("/api/entries", json=body).json()["id"]

    similar = client.get(f"/api/entries/{ids['まって']}").json()["similar_entries"]

    assert [s["japanese_text"] for s in similar] == ["ちょっと待って"]


def test_kana_heavy_phrases_without_shared_characters_need_a_high_similarity(
    client: TestClient, embedder: FakeEmbedder
) -> None:
    # Short phrases with only a kanji or two drift together too
    # (嬉しい/帰りたい ~0.81), but true paraphrases still score high
    # (腹へった/お腹すいた ~0.99).
    embedder.vectors.update(
        {"嬉しい": [1.0, 0.0], "お腹すいた": unit_at(0.95), "帰りたい": unit_at(0.85)}
    )
    ids = {}
    for text in ("嬉しい", "お腹すいた", "帰りたい"):
        body = {"type": "phrase", "japanese_text": text, "expressions": EXPRESSIONS}
        ids[text] = client.post("/api/entries", json=body).json()["id"]

    similar = client.get(f"/api/entries/{ids['嬉しい']}").json()["similar_entries"]

    assert [s["japanese_text"] for s in similar] == ["お腹すいた"]


def test_phrases_mostly_in_kanji_use_the_plain_threshold(
    client: TestClient, embedder: FakeEmbedder
) -> None:
    embedder.vectors.update({"明日雨らしい": [1.0, 0.0], "今日は雨": unit_at(0.60)})
    ids = {}
    for text in ("明日雨らしい", "今日は雨"):
        body = {"type": "phrase", "japanese_text": text, "expressions": EXPRESSIONS}
        ids[text] = client.post("/api/entries", json=body).json()["id"]

    similar = client.get(f"/api/entries/{ids['明日雨らしい']}").json()["similar_entries"]

    assert [s["japanese_text"] for s in similar] == ["今日は雨"]
