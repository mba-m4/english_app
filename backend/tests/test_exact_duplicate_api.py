from fastapi.testclient import TestClient
from httpx import Response


def _create(client: TestClient, japanese_text: str) -> Response:
    return client.post(
        "/api/entries",
        json={
            "type": "phrase",
            "japanese_text": japanese_text,
            "expressions": [{"english_text": "x", "formality": "casual", "source": "manual"}],
        },
    )


def test_create_rejects_the_exact_same_japanese_text(client: TestClient) -> None:
    existing = _create(client, "あいつむかつく").json()

    # Width and whitespace differences don't make it a different phrase.
    for text in ("あいつむかつく", " あいつ　むかつく ", "あいつ むかつく"):
        response = _create(client, text)
        assert response.status_code == 409, text
        error = response.json()["error"]
        assert error["code"] == "ENTRY_ALREADY_EXISTS"
        assert error["details"]["entry_id"] == existing["id"]

    assert client.get("/api/entries").json()["total"] == 1


def test_create_allows_spelling_variants(client: TestClient) -> None:
    _create(client, "疲れた")

    assert _create(client, "疲れたー").status_code == 201
    assert _create(client, "つかれた").status_code == 201


def test_patch_rejects_renaming_to_another_entrys_text(client: TestClient) -> None:
    first = _create(client, "疲れた").json()
    second = _create(client, "眠い").json()

    response = client.patch(f"/api/entries/{second['id']}", json={"japanese_text": "疲れた"})

    assert response.status_code == 409
    assert response.json()["error"]["details"]["entry_id"] == first["id"]


def test_patch_allows_keeping_its_own_text(client: TestClient) -> None:
    entry = _create(client, "疲れた").json()

    response = client.patch(
        f"/api/entries/{entry['id']}", json={"japanese_text": "疲れた", "note": "メモ"}
    )

    assert response.status_code == 200
