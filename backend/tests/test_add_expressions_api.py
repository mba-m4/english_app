from typing import Any

from fastapi.testclient import TestClient

NEW_EXPRESSION: dict[str, Any] = {
    "english_text": "I'm beat.",
    "formality": "slang",
    "nuance": "かなりくだけた言い方",
    "source": "ai",
    "example_sentences": [
        {"english_sentence": "I'm beat after work.", "japanese_translation": "仕事終わりでヘトヘト"}
    ],
}


def _create(client: TestClient) -> int:
    body = {
        "type": "phrase",
        "japanese_text": "疲れた",
        "expressions": [{"english_text": "I'm tired.", "formality": "neutral", "source": "manual"}],
    }
    entry_id: int = client.post("/api/entries", json=body).json()["id"]
    return entry_id


def test_add_expressions_appends_to_existing_entry(client: TestClient) -> None:
    entry_id = _create(client)

    response = client.post(
        f"/api/entries/{entry_id}/expressions", json={"expressions": [NEW_EXPRESSION]}
    )

    assert response.status_code == 201
    body = response.json()
    assert body["id"] == entry_id
    assert [e["english_text"] for e in body["expressions"]] == ["I'm tired.", "I'm beat."]
    added = body["expressions"][1]
    assert added["source"] == "ai"
    assert added["example_sentences"][0]["japanese_translation"] == "仕事終わりでヘトヘト"


def test_add_expressions_requires_at_least_one(client: TestClient) -> None:
    entry_id = _create(client)

    response = client.post(f"/api/entries/{entry_id}/expressions", json={"expressions": []})

    assert response.status_code == 422


def test_add_expressions_to_missing_entry_returns_entry_not_found(client: TestClient) -> None:
    response = client.post("/api/entries/999/expressions", json={"expressions": [NEW_EXPRESSION]})

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "ENTRY_NOT_FOUND"
