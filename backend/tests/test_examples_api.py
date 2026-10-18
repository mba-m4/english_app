from fastapi.testclient import TestClient

from tests.test_expressions_api import _create


def _examples(client: TestClient, entry_id: int) -> list[dict[str, object]]:
    detail = client.get(f"/api/entries/{entry_id}").json()
    examples: list[dict[str, object]] = detail["expressions"][0]["example_sentences"]
    return examples


def test_add_example_to_an_expression(client: TestClient) -> None:
    entry = _create(client, "I'm tired.")
    expression_id = entry["expressions"][0]["id"]

    response = client.post(
        f"/api/expressions/{expression_id}/examples",
        json={"english_sentence": " I'm so tired today. ", "japanese_translation": "今日疲れた"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["english_sentence"] == "I'm so tired today."
    assert body["japanese_translation"] == "今日疲れた"
    assert [e["id"] for e in _examples(client, entry["id"])][-1] == body["id"]
    assert len(_examples(client, entry["id"])) == 2


def test_add_example_validates_input_and_expression(client: TestClient) -> None:
    entry = _create(client, "I'm tired.")
    expression_id = entry["expressions"][0]["id"]

    for payload in (
        {"english_sentence": " ", "japanese_translation": "x"},
        {"english_sentence": "x"},
    ):
        response = client.post(f"/api/expressions/{expression_id}/examples", json=payload)
        assert response.status_code == 422, payload

    response = client.post(
        "/api/expressions/999/examples",
        json={"english_sentence": "x", "japanese_translation": "x"},
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "EXPRESSION_NOT_FOUND"


def test_update_example_partially(client: TestClient) -> None:
    entry = _create(client, "I'm tired.")
    example = entry["expressions"][0]["example_sentences"][0]

    response = client.patch(
        f"/api/examples/{example['id']}", json={"japanese_translation": "マジで"}
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": example["id"],
        "english_sentence": "I'm tired. Really.",
        "japanese_translation": "マジで",
    }


def test_update_example_rejects_blank_or_null(client: TestClient) -> None:
    entry = _create(client, "I'm tired.")
    example_id = entry["expressions"][0]["example_sentences"][0]["id"]

    for payload in (
        {"english_sentence": " "},
        {"english_sentence": None},
        {"japanese_translation": None},
    ):
        assert client.patch(f"/api/examples/{example_id}", json=payload).status_code == 422


def test_delete_example_even_the_last_one(client: TestClient) -> None:
    entry = _create(client, "I'm tired.")
    example_id = entry["expressions"][0]["example_sentences"][0]["id"]

    response = client.delete(f"/api/examples/{example_id}")

    assert response.status_code == 204
    assert _examples(client, entry["id"]) == []


def test_missing_example_returns_example_not_found(client: TestClient) -> None:
    assert client.patch("/api/examples/999", json={"english_sentence": "x"}).status_code == 404
    response = client.delete("/api/examples/999")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "EXAMPLE_NOT_FOUND"
