from typing import Any

from fastapi.testclient import TestClient


def _vocab(surface: str, headword: str, meaning: str, cefr: str, kind: str = "word") -> Any:
    return {
        "surface": surface,
        "headword": headword,
        "kind": kind,
        "part_of_speech": "adjective",
        "meaning_ja": meaning,
        "cefr": cefr,
    }


def _save(
    client: TestClient,
    japanese_text: str,
    english_text: str,
    vocabulary: list[Any],
    tag_ids: list[int] | None = None,
) -> Any:
    response = client.post(
        "/api/entries",
        json={
            "type": "phrase",
            "japanese_text": japanese_text,
            "tag_ids": tag_ids or [],
            "expressions": [
                {
                    "english_text": english_text,
                    "formality": "neutral",
                    "source": "ai",
                    "vocabulary": vocabulary,
                }
            ],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _seed(client: TestClient) -> dict[str, Any]:
    daily = client.post("/api/tags", json={"name": "日常"}).json()
    travel = client.post("/api/tags", json={"name": "旅行"}).json()
    _save(
        client,
        "おなかすいた",
        "Hungry?",
        [_vocab("Hungry", "hungry", "おなかがすいた", "A1")],
        tag_ids=[daily["id"]],
    )
    _save(
        client,
        "空港どこ？",
        "Where's the airport?",
        [
            _vocab("airport", "airport", "空港", "A2"),
            _vocab("Where", "where", "どこ", "A1"),
            _vocab("the", "the", "その", "A1"),
        ],
        tag_ids=[travel["id"]],
    )
    _save(
        client,
        "むかつく",
        "He gets on my nerves.",
        [_vocab("gets on my nerves", "get on someone's nerves", "イライラさせる", "B2", "idiom")],
    )
    return {"daily": daily, "travel": travel}


def _headwords(body: Any) -> list[str]:
    return [item["headword"] for item in body["items"]]


def test_list_filters_by_kind(client: TestClient) -> None:
    _seed(client)

    idioms = client.get("/api/vocab", params={"kind": "idiom"}).json()

    assert _headwords(idioms) == ["get on someone's nerves"]
    assert idioms["total"] == 1


def test_list_filters_by_cefr_and_undetermined(client: TestClient) -> None:
    _seed(client)

    a2 = client.get("/api/vocab", params={"cefr": "A2"}).json()
    undetermined = client.get("/api/vocab", params={"cefr": "none", "kind": "word"}).json()

    assert _headwords(a2) == ["airport"]
    # Words the AI gave no info for ("he", "my", "nerve", ...).
    assert "nerve" in _headwords(undetermined)
    assert "airport" not in _headwords(undetermined)


def test_list_filters_by_scene_tag(client: TestClient) -> None:
    tags = _seed(client)

    body = client.get("/api/vocab", params={"tag_id": tags["daily"]["id"]}).json()

    assert _headwords(body) == ["hungry"]


def test_list_searches_headwords_and_meanings(client: TestClient) -> None:
    _seed(client)

    assert _headwords(client.get("/api/vocab", params={"query": "air"}).json()) == ["airport"]
    assert _headwords(client.get("/api/vocab", params={"query": "空港"}).json()) == ["airport"]


def test_list_items_show_meanings_level_and_phrase_count(client: TestClient) -> None:
    _seed(client)

    [item] = client.get("/api/vocab", params={"query": "hungry"}).json()["items"]

    assert item["kind"] == "word"
    assert item["cefr"] == "A1"
    assert item["meanings"] == ["おなかがすいた"]
    assert item["occurrence_count"] == 1
    assert [t["name"] for t in item["tags"]] == ["日常"]


def test_list_pages_newest_first(client: TestClient) -> None:
    _seed(client)

    body = client.get("/api/vocab", params={"page_size": 2, "kind": "word"}).json()

    assert body["page_size"] == 2
    assert len(body["items"]) == 2
    assert body["total"] > 2
    # The idiom phrase was saved last; its words come first.
    assert _headwords(body) == ["nerve", "my"]


def test_overview_counts_by_kind_level_and_scene(client: TestClient) -> None:
    tags = _seed(client)

    body = client.get("/api/vocab/overview").json()

    assert body["kinds"] == {"word": body["total"] - 1, "idiom": 1}
    assert body["cefr"]["A1"] == 3  # hungry, where, the
    assert body["cefr"]["A2"] == 1
    assert body["cefr"]["B2"] == 1
    assert body["cefr"]["C2"] == 0
    assert body["cefr"]["none"] == body["total"] - 5
    by_tag = {t["name"]: t["count"] for t in body["tags"]}
    assert by_tag == {"日常": 1, "旅行": 3}  # where, the, airport
    assert {t["id"] for t in body["tags"]} == {tags["daily"]["id"], tags["travel"]["id"]}


def test_detail_shows_meanings_and_the_phrases_it_came_from(client: TestClient) -> None:
    _seed(client)
    second = _save(
        client,
        "おなかすいた？",
        "Are you hungry?",
        [_vocab("hungry", "hungry", "おなかがすいた", "A1")],
    )
    [item] = client.get("/api/vocab", params={"query": "hungry"}).json()["items"]

    body = client.get(f"/api/vocab/{item['id']}").json()

    assert body["headword"] == "hungry"
    assert [(m["meaning_ja"], m["part_of_speech"]) for m in body["meanings"]] == [
        ("おなかがすいた", "adjective")
    ]
    phrases = [(o["english_text"], o["japanese_text"]) for o in body["occurrences"]]
    # Newest phrase first.
    assert phrases == [("Are you hungry?", "おなかすいた？"), ("Hungry?", "おなかすいた")]
    assert body["occurrences"][0]["entry_id"] == second["id"]
    assert body["occurrences"][0]["meaning_ja"] == "おなかがすいた"


def test_detail_of_unknown_item_is_404(client: TestClient) -> None:
    response = client.get("/api/vocab/999")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "VOCAB_NOT_FOUND"


def test_patch_changes_level_and_replaces_scene_tags(client: TestClient) -> None:
    tags = _seed(client)
    [item] = client.get("/api/vocab", params={"query": "hungry"}).json()["items"]

    body = client.patch(
        f"/api/vocab/{item['id']}", json={"cefr": "A2", "tag_ids": [tags["travel"]["id"]]}
    ).json()

    assert body["cefr"] == "A2"
    assert [t["name"] for t in body["tags"]] == ["旅行"]


def test_patch_can_clear_the_level(client: TestClient) -> None:
    _seed(client)
    [item] = client.get("/api/vocab", params={"query": "hungry"}).json()["items"]

    body = client.patch(f"/api/vocab/{item['id']}", json={"cefr": None}).json()

    assert body["cefr"] is None


def test_patch_rejects_unknown_tags_and_levels(client: TestClient) -> None:
    _seed(client)
    [item] = client.get("/api/vocab", params={"query": "hungry"}).json()["items"]

    assert client.patch(f"/api/vocab/{item['id']}", json={"tag_ids": [999]}).status_code == 404
    assert client.patch(f"/api/vocab/{item['id']}", json={"cefr": "D1"}).status_code == 422


def test_overview_lists_scenes_without_words_too(client: TestClient) -> None:
    client.post("/api/tags", json={"name": "ビジネス"})

    body = client.get("/api/vocab/overview").json()

    assert [(t["name"], t["count"]) for t in body["tags"]] == [("ビジネス", 0)]
    assert body["total"] == 0


def test_delete_removes_the_item_but_keeps_the_phrase(client: TestClient) -> None:
    _seed(client)
    [item] = client.get("/api/vocab", params={"query": "hungry"}).json()["items"]

    response = client.delete(f"/api/vocab/{item['id']}")

    assert response.status_code == 204
    assert client.get(f"/api/vocab/{item['id']}").status_code == 404
    assert client.get("/api/entries", params={"query": "Hungry"}).json()["total"] == 1


def test_delete_of_unknown_item_is_404(client: TestClient) -> None:
    assert client.delete("/api/vocab/999").status_code == 404


def test_detail_shows_the_example_sentences_of_each_phrase(client: TestClient) -> None:
    response = client.post(
        "/api/entries",
        json={
            "type": "phrase",
            "japanese_text": "予約",
            "expressions": [
                {
                    "english_text": "reservation",
                    "formality": "neutral",
                    "source": "ai",
                    "example_sentences": [
                        {
                            "english_sentence": "I made a reservation for two.",
                            "japanese_translation": "2名で予約しました",
                        }
                    ],
                    "vocabulary": [_vocab("reservation", "reservation", "予約", "B1")],
                }
            ],
        },
    )
    assert response.status_code == 201
    [item] = client.get("/api/vocab", params={"query": "reservation"}).json()["items"]

    [occurrence] = client.get(f"/api/vocab/{item['id']}").json()["occurrences"]

    assert occurrence["examples"] == [
        {
            "english_sentence": "I made a reservation for two.",
            "japanese_translation": "2名で予約しました",
        }
    ]
