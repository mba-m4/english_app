from typing import Any

from fastapi.testclient import TestClient

ENTRY_PAYLOAD: dict[str, Any] = {
    "type": "phrase",
    "japanese_text": "あいつマジむかつくんだよねー",
    "note": "友達との会話で使う",
    "expressions": [
        {
            "english_text": "He's getting on my nerves.",
            "formality": "casual",
            "nuance": "苛立ちが蓄積している感じのニュアンス",
            "source": "manual",
            "example_sentences": [
                {
                    "english_sentence": "That guy is really getting on my nerves lately.",
                    "japanese_translation": "あいつ最近マジでむかつくんだよね",
                }
            ],
        }
    ],
}


def test_create_entry_returns_201_with_nested_expressions(client: TestClient) -> None:
    response = client.post("/api/entries", json=ENTRY_PAYLOAD)

    assert response.status_code == 201
    body = response.json()
    assert isinstance(body["id"], int)
    assert body["type"] == "phrase"
    assert body["japanese_text"] == "あいつマジむかつくんだよねー"
    assert body["note"] == "友達との会話で使う"
    assert body["created_at"] and body["updated_at"]

    [expression] = body["expressions"]
    assert isinstance(expression["id"], int)
    assert expression["english_text"] == "He's getting on my nerves."
    assert expression["formality"] == "casual"
    assert expression["source"] == "manual"
    [example] = expression["example_sentences"]
    assert isinstance(example["id"], int)
    assert example["japanese_translation"] == "あいつ最近マジでむかつくんだよね"


def test_create_entry_without_expressions_is_allowed(client: TestClient) -> None:
    response = client.post("/api/entries", json={"type": "word", "japanese_text": "むかつく"})

    assert response.status_code == 201
    body = response.json()
    assert body["note"] is None
    assert body["expressions"] == []


def test_get_entry_returns_detail(client: TestClient) -> None:
    created = client.post("/api/entries", json=ENTRY_PAYLOAD).json()

    response = client.get(f"/api/entries/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


def test_get_missing_entry_returns_entry_not_found(client: TestClient) -> None:
    response = client.get("/api/entries/999")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "ENTRY_NOT_FOUND"
