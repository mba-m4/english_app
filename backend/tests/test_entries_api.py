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


def test_create_entry_requires_at_least_one_expression(client: TestClient) -> None:
    for payload in (
        {"type": "word", "japanese_text": "むかつく"},
        {"type": "word", "japanese_text": "むかつく", "expressions": []},
    ):
        response = client.post("/api/entries", json=payload)

        assert response.status_code == 422, payload
        fields = {tuple(e["loc"]) for e in response.json()["error"]["details"]["errors"]}
        assert ("body", "expressions") in fields


def test_create_entry_note_defaults_to_null(client: TestClient) -> None:
    payload = {k: v for k, v in ENTRY_PAYLOAD.items() if k != "note"}

    assert client.post("/api/entries", json=payload).json()["note"] is None


def test_get_entry_returns_detail(client: TestClient) -> None:
    created = client.post("/api/entries", json=ENTRY_PAYLOAD).json()

    response = client.get(f"/api/entries/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


def test_get_missing_entry_returns_entry_not_found(client: TestClient) -> None:
    response = client.get("/api/entries/999")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "ENTRY_NOT_FOUND"


def _create(client: TestClient, japanese_text: str, english: list[str] | None = None) -> int:
    payload = {
        "type": "phrase",
        "japanese_text": japanese_text,
        "expressions": [
            {"english_text": text, "formality": "neutral", "source": "manual"}
            for text in english or ["Placeholder."]
        ],
    }
    entry_id: int = client.post("/api/entries", json=payload).json()["id"]
    return entry_id


def test_list_entries_returns_newest_first_with_expression_count(client: TestClient) -> None:
    first = _create(client, "疲れた", ["I'm tired."])
    second = _create(client, "マジむかつく", ["He's so annoying.", "He's getting on my nerves."])

    response = client.get("/api/entries")

    assert response.status_code == 200
    body = response.json()
    for item in body["items"]:
        assert item.pop("created_at").endswith("Z")
    assert body == {
        "items": [
            {
                "id": second,
                "type": "phrase",
                "japanese_text": "マジむかつく",
                "expression_count": 2,
                "first_expression": "He's so annoying.",
                "tags": [],
            },
            {
                "id": first,
                "type": "phrase",
                "japanese_text": "疲れた",
                "expression_count": 1,
                "first_expression": "I'm tired.",
                "tags": [],
            },
        ],
        "total": 2,
        "page": 1,
        "page_size": 20,
    }


def test_list_entries_first_expression_is_the_earliest_remaining_one(
    client: TestClient,
) -> None:
    entry_id = _create(client, "疲れた", ["I'm tired.", "I'm beat."])
    detail = client.get(f"/api/entries/{entry_id}").json()
    client.delete(f"/api/expressions/{detail['expressions'][0]['id']}")
    client.post(
        f"/api/entries/{entry_id}/expressions",
        json={
            "expressions": [
                {"english_text": "I'm worn out.", "formality": "neutral", "source": "manual"}
            ]
        },
    )

    item = client.get("/api/entries").json()["items"][0]

    assert item["first_expression"] == "I'm beat."


def test_list_entries_paginates(client: TestClient) -> None:
    ids = [_create(client, f"フレーズ{i}") for i in range(3)]

    body = client.get("/api/entries", params={"page": 2, "page_size": 2}).json()

    assert [item["id"] for item in body["items"]] == [ids[0]]
    assert body["total"] == 3
    assert body["page"] == 2
    assert body["page_size"] == 2


def test_list_entries_query_matches_japanese_or_english_text(client: TestClient) -> None:
    by_japanese = _create(client, "あいつマジむかつく")
    by_english = _create(client, "イライラする", ["It really annoys me."])
    _create(client, "疲れた", ["I'm tired."])

    body = client.get("/api/entries", params={"query": "むかつ"}).json()
    assert [item["id"] for item in body["items"]] == [by_japanese]

    body = client.get("/api/entries", params={"query": "ANNOY"}).json()
    assert [item["id"] for item in body["items"]] == [by_english]
    assert body["total"] == 1


def test_list_entries_rejects_out_of_range_page_size(client: TestClient) -> None:
    response = client.get("/api/entries", params={"page_size": 101})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_patch_entry_updates_only_given_fields(client: TestClient) -> None:
    created = client.post("/api/entries", json=ENTRY_PAYLOAD).json()

    response = client.patch(f"/api/entries/{created['id']}", json={"japanese_text": "ムカつく"})

    assert response.status_code == 200
    body = response.json()
    assert body["japanese_text"] == "ムカつく"
    assert body["note"] == created["note"]
    assert body["type"] == created["type"]
    assert body["expressions"] == created["expressions"]
    assert client.get(f"/api/entries/{created['id']}").json()["japanese_text"] == "ムカつく"


def test_patch_entry_can_clear_note(client: TestClient) -> None:
    created = client.post("/api/entries", json=ENTRY_PAYLOAD).json()

    body = client.patch(f"/api/entries/{created['id']}", json={"note": None}).json()

    assert body["note"] is None


def test_patch_entry_rejects_null_or_blank_required_fields(client: TestClient) -> None:
    created = client.post("/api/entries", json=ENTRY_PAYLOAD).json()

    for payload in ({"japanese_text": " "}, {"japanese_text": None}, {"type": None}):
        response = client.patch(f"/api/entries/{created['id']}", json=payload)
        assert response.status_code == 422, payload


def test_patch_missing_entry_returns_entry_not_found(client: TestClient) -> None:
    response = client.patch("/api/entries/999", json={"note": "x"})

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "ENTRY_NOT_FOUND"


def test_delete_entry_returns_204_and_removes_it(client: TestClient) -> None:
    created = client.post("/api/entries", json=ENTRY_PAYLOAD).json()

    response = client.delete(f"/api/entries/{created['id']}")

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/api/entries/{created['id']}").status_code == 404
    assert client.get("/api/entries").json()["total"] == 0


def test_delete_missing_entry_returns_entry_not_found(client: TestClient) -> None:
    response = client.delete("/api/entries/999")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "ENTRY_NOT_FOUND"


def test_entry_timestamps_are_serialized_as_utc(client: TestClient) -> None:
    body = client.post("/api/entries", json=ENTRY_PAYLOAD).json()

    for field in ("created_at", "updated_at"):
        assert body[field].endswith("Z"), body[field]
