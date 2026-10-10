from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ExampleSentence


def _create(client: TestClient, *english_texts: str) -> dict[str, Any]:
    body = {
        "type": "phrase",
        "japanese_text": "疲れた",
        "expressions": [
            {
                "english_text": text,
                "formality": "neutral",
                "source": "ai",
                "example_sentences": [
                    {"english_sentence": f"{text} Really.", "japanese_translation": "ほんとに"}
                ],
            }
            for text in english_texts
        ],
    }
    entry: dict[str, Any] = client.post("/api/entries", json=body).json()
    return entry


def test_delete_expression_removes_it_and_its_examples(
    client: TestClient, db_session: Session
) -> None:
    entry = _create(client, "I'm tired.", "I'm beat.")
    unwanted = entry["expressions"][1]["id"]

    response = client.delete(f"/api/expressions/{unwanted}")

    assert response.status_code == 204
    detail = client.get(f"/api/entries/{entry['id']}").json()
    assert [e["english_text"] for e in detail["expressions"]] == ["I'm tired."]
    assert db_session.scalar(select(func.count()).select_from(ExampleSentence)) == 1


def test_delete_last_expression_is_refused(client: TestClient) -> None:
    entry = _create(client, "I'm tired.")
    only = entry["expressions"][0]["id"]

    response = client.delete(f"/api/expressions/{only}")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "LAST_EXPRESSION"
    detail = client.get(f"/api/entries/{entry['id']}").json()
    assert len(detail["expressions"]) == 1


def test_delete_missing_expression_returns_expression_not_found(client: TestClient) -> None:
    response = client.delete("/api/expressions/999")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "EXPRESSION_NOT_FOUND"
