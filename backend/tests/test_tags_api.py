from fastapi.testclient import TestClient


def test_create_tag_returns_it_with_default_color(client: TestClient) -> None:
    response = client.post("/api/tags", json={"name": " 感情 "})

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "感情"
    assert body["color"] == "#2F6E58"
    assert isinstance(body["id"], int)


def test_create_tag_accepts_a_hex_color(client: TestClient) -> None:
    body = client.post("/api/tags", json={"name": "口語", "color": "#AA3300"}).json()

    assert body["color"] == "#AA3300"


def test_create_tag_rejects_blank_name_and_bad_color(client: TestClient) -> None:
    for payload in ({"name": " "}, {"name": "x", "color": "red"}):
        response = client.post("/api/tags", json=payload)
        assert response.status_code == 422, payload


def test_create_duplicate_tag_returns_conflict_with_existing_id(client: TestClient) -> None:
    existing = client.post("/api/tags", json={"name": "感情"}).json()

    response = client.post("/api/tags", json={"name": "感情"})

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "TAG_ALREADY_EXISTS"
    assert error["details"]["tag_id"] == existing["id"]


def test_list_tags_sorted_by_name(client: TestClient) -> None:
    for name in ("職場", "感情", "口語"):
        client.post("/api/tags", json={"name": name})

    response = client.get("/api/tags")

    assert response.status_code == 200
    assert [t["name"] for t in response.json()] == sorted(["職場", "感情", "口語"])


def _entry_with_tags(client: TestClient, japanese_text: str, tag_ids: list[int]) -> int:
    entry_id: int = client.post(
        "/api/entries",
        json={
            "type": "phrase",
            "japanese_text": japanese_text,
            "tag_ids": tag_ids,
            "expressions": [{"english_text": "x", "formality": "casual", "source": "manual"}],
        },
    ).json()["id"]
    return entry_id


def test_list_tags_includes_entry_counts(client: TestClient) -> None:
    work = client.post("/api/tags", json={"name": "仕事"}).json()["id"]
    feeling = client.post("/api/tags", json={"name": "感情"}).json()["id"]
    _entry_with_tags(client, "疲れた", [work, feeling])
    _entry_with_tags(client, "会議だるい", [work])

    counts = {t["name"]: t["entry_count"] for t in client.get("/api/tags").json()}

    assert counts == {"仕事": 2, "感情": 1}


def test_rename_tag_and_change_color(client: TestClient) -> None:
    tag_id = client.post("/api/tags", json={"name": "仕事"}).json()["id"]

    response = client.patch(f"/api/tags/{tag_id}", json={"name": " 職場 ", "color": "#AA3300"})

    assert response.status_code == 200
    assert response.json() == {"id": tag_id, "name": "職場", "color": "#AA3300", "kind": "scene"}


def test_rename_tag_to_an_existing_name_conflicts(client: TestClient) -> None:
    work = client.post("/api/tags", json={"name": "仕事"}).json()["id"]
    feeling = client.post("/api/tags", json={"name": "感情"}).json()["id"]

    response = client.patch(f"/api/tags/{feeling}", json={"name": "仕事"})

    assert response.status_code == 409
    assert response.json()["error"]["details"]["tag_id"] == work
    assert client.patch(f"/api/tags/{work}", json={"name": "仕事"}).status_code == 200


def test_rename_tag_rejects_blank_or_null_name(client: TestClient) -> None:
    tag_id = client.post("/api/tags", json={"name": "仕事"}).json()["id"]

    for payload in ({"name": " "}, {"name": None}, {"color": None}):
        assert client.patch(f"/api/tags/{tag_id}", json=payload).status_code == 422, payload


def test_delete_tag_removes_it_from_entries_but_keeps_them(client: TestClient) -> None:
    tag_id = client.post("/api/tags", json={"name": "仕事"}).json()["id"]
    entry_id = _entry_with_tags(client, "疲れた", [tag_id])

    response = client.delete(f"/api/tags/{tag_id}")

    assert response.status_code == 204
    assert client.get("/api/tags").json() == []
    assert client.get(f"/api/entries/{entry_id}").json()["tags"] == []


def test_patch_or_delete_missing_tag_returns_tag_not_found(client: TestClient) -> None:
    assert client.patch("/api/tags/999", json={"name": "x"}).status_code == 404
    response = client.delete("/api/tags/999")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "TAG_NOT_FOUND"


def test_list_tags_counts_tagged_words_separately_from_phrases(client: TestClient) -> None:
    # The tags screen links to the word list, so it needs the number of words too.
    travel = client.post("/api/tags", json={"name": "旅行"}).json()["id"]
    word = {"kind": "word", "part_of_speech": "noun", "cefr": "A1"}
    client.post(
        "/api/entries",
        json={
            "type": "phrase",
            "japanese_text": "空港で傘を買った",
            "tag_ids": [travel],
            "expressions": [
                {
                    "english_text": "I bought an umbrella at the airport.",
                    "formality": "neutral",
                    "source": "ai",
                    "vocabulary": [
                        {**word, "surface": "umbrella", "headword": "umbrella", "meaning_ja": "傘"},
                        {**word, "surface": "airport", "headword": "airport", "meaning_ja": "空港"},
                    ],
                }
            ],
        },
    )

    (tag,) = client.get("/api/tags").json()
    words = client.get("/api/vocab", params={"tag_id": travel}).json()

    assert tag["entry_count"] == 1
    assert tag["vocab_count"] == words["total"] >= 2
