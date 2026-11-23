from typing import Any

from fastapi.testclient import TestClient

TIRED = {
    "type": "phrase",
    "japanese_text": "疲れた",
    "note": "仕事帰りに",
    "expressions": [
        {
            "english_text": "I'm beat.",
            "formality": "casual",
            "nuance": "くだけた言い方",
            "source": "ai",
            "example_sentences": [
                {"english_sentence": "I'm beat, let's go home.", "japanese_translation": "疲れた"}
            ],
        },
        {"english_text": "I'm tired.", "formality": "neutral", "source": "manual"},
    ],
}


def _seed(client: TestClient) -> None:
    work = client.post("/api/tags", json={"name": "仕事"}).json()["id"]
    client.post("/api/entries", json={**TIRED, "tag_ids": [work]})
    client.post(
        "/api/entries",
        json={
            "type": "word",
            "japanese_text": "むかつく",
            "expressions": [{"english_text": "annoying", "formality": "casual", "source": "ai"}],
        },
    )


def test_export_downloads_every_entry_without_ids_or_study_state(client: TestClient) -> None:
    _seed(client)

    response = client.get("/api/wordbook/export")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert response.headers["content-disposition"].startswith(
        'attachment; filename="english_app-wordbook-'
    )
    body = response.json()
    assert body["version"] == 1
    tired = next(e for e in body["entries"] if e["japanese_text"] == "疲れた")
    assert tired == {
        "type": "phrase",
        "japanese_text": "疲れた",
        "note": "仕事帰りに",
        "tags": ["仕事"],
        "expressions": [
            {
                "english_text": "I'm beat.",
                "formality": "casual",
                "nuance": "くだけた言い方",
                "source": "ai",
                "example_sentences": [
                    {
                        "english_sentence": "I'm beat, let's go home.",
                        "japanese_translation": "疲れた",
                    }
                ],
                "vocabulary": [],
            },
            {
                "english_text": "I'm tired.",
                "formality": "neutral",
                "nuance": None,
                "source": "manual",
                "example_sentences": [],
                "vocabulary": [],
            },
        ],
    }
    assert len(body["entries"]) == 2


def _wordbook(*entries: dict[str, Any]) -> dict[str, Any]:
    return {"version": 1, "entries": list(entries)}


def test_import_creates_entries_and_finds_or_creates_tags(client: TestClient) -> None:
    existing_tag = client.post("/api/tags", json={"name": "仕事"}).json()["id"]

    response = client.post(
        "/api/wordbook/import", json=_wordbook({**TIRED, "tags": ["仕事", "感情"]})
    )

    assert response.status_code == 200
    assert response.json() == {"created": 1, "skipped": []}
    entries = client.get("/api/entries").json()["items"]
    assert [e["japanese_text"] for e in entries] == ["疲れた"]
    detail = client.get(f"/api/entries/{entries[0]['id']}").json()
    assert detail["note"] == "仕事帰りに"
    assert {t["name"] for t in detail["tags"]} == {"仕事", "感情"}
    assert existing_tag in {t["id"] for t in detail["tags"]}
    assert [e["english_text"] for e in detail["expressions"]] == ["I'm beat.", "I'm tired."]
    assert detail["expressions"][0]["example_sentences"][0]["english_sentence"] == (
        "I'm beat, let's go home."
    )


def test_import_skips_phrases_already_registered_or_repeated(client: TestClient) -> None:
    _seed(client)
    new = {
        "type": "phrase",
        "japanese_text": "眠い",
        "expressions": [{"english_text": "I'm sleepy.", "formality": "casual", "source": "ai"}],
    }

    response = client.post(
        "/api/wordbook/import",
        json=_wordbook({**TIRED, "japanese_text": " 疲れた "}, new, {**new, "note": "2回目"}),
    )

    assert response.json() == {"created": 1, "skipped": ["疲れた", "眠い"]}
    assert client.get("/api/entries").json()["total"] == 3


def test_export_then_import_round_trips(client: TestClient) -> None:
    _seed(client)
    exported = client.get("/api/wordbook/export").json()
    for entry in client.get("/api/entries").json()["items"]:
        client.delete(f"/api/entries/{entry['id']}")

    response = client.post("/api/wordbook/import", json=exported)

    assert response.json() == {"created": 2, "skipped": []}
    again = client.get("/api/wordbook/export").json()
    assert again["entries"] == exported["entries"]
    assert again["words"] == exported["words"]


def test_import_rejects_invalid_wordbooks_without_creating_anything(client: TestClient) -> None:
    no_expressions = {**TIRED, "japanese_text": "眠い", "expressions": []}
    for payload in (
        _wordbook(TIRED, no_expressions),
        {"version": 2, "entries": [TIRED]},
        {"entries": [TIRED]},
    ):
        assert client.post("/api/wordbook/import", json=payload).status_code == 422, payload
    assert client.get("/api/entries").json()["total"] == 0


def test_import_registers_the_words_with_the_vocabulary_in_the_file(client: TestClient) -> None:
    beat = {
        "surface": "beat",
        "headword": "beat",
        "kind": "word",
        "part_of_speech": "adjective",
        "meaning_ja": "疲れ切った",
        "cefr": "B2",
    }
    item = {
        **TIRED,
        "tags": ["日常"],
        "expressions": [{**TIRED["expressions"][0], "vocabulary": [beat]}],  # type: ignore[index]
    }

    client.post("/api/wordbook/import", json=_wordbook(item))

    [word] = client.get("/api/vocab", params={"query": "beat"}).json()["items"]
    assert word["cefr"] == "B2"
    assert word["meanings"] == ["疲れ切った"]
    assert [t["name"] for t in word["tags"]] == ["日常"]
    # Words without info in the file are registered too, undetermined: I and be from the
    # phrase, let, us, go and home from its example sentence.
    assert client.get("/api/vocab", params={"cefr": "none"}).json()["total"] == 6


BEAT = {
    "surface": "beat",
    "headword": "beat",
    "kind": "word",
    "part_of_speech": "adjective",
    "meaning_ja": "疲れ切った",
    "cefr": "B2",
}


def _save_beat(client: TestClient, tag_id: int) -> None:
    beat = {**TIRED["expressions"][0], "vocabulary": [BEAT]}  # type: ignore[index]
    client.post("/api/entries", json={**TIRED, "tag_ids": [tag_id], "expressions": [beat]})


def _word(client: TestClient, headword: str) -> Any:
    [item] = [
        i
        for i in client.get("/api/vocab", params={"query": headword}).json()["items"]
        if i["headword"] == headword
    ]
    return client.get(f"/api/vocab/{item['id']}").json()


def test_export_carries_each_words_meanings_level_and_scenes(client: TestClient) -> None:
    daily = client.post("/api/tags", json={"name": "日常"}).json()["id"]
    travel = client.post("/api/tags", json={"name": "旅行"}).json()["id"]
    _save_beat(client, daily)
    # The user's own corrections are part of the word book too.
    beat = _word(client, "beat")
    client.patch(f"/api/vocab/{beat['id']}", json={"cefr": "C1", "tag_ids": [travel]})

    body = client.get("/api/wordbook/export").json()

    [expression] = body["entries"][0]["expressions"]
    # The meaning each word has in this phrase, so the link survives a re-import.
    # Saved labels come back in the app's Japanese set.
    assert expression["vocabulary"] == [{**BEAT, "cefr": "C1", "part_of_speech": "形容詞"}]
    words = {w["headword"]: w for w in body["words"]}
    assert words["beat"] == {
        "kind": "word",
        "headword": "beat",
        "cefr": "C1",
        "meanings": [{"meaning_ja": "疲れ切った", "part_of_speech": "形容詞"}],
        "tags": ["旅行"],
    }
    # Words split from the phrase without AI info are listed as they are.
    assert words["home"] == {
        "kind": "word",
        "headword": "home",
        "cefr": None,
        "meanings": [],
        "tags": ["日常"],
    }


def test_round_trip_keeps_words_whose_phrases_were_deleted(client: TestClient) -> None:
    daily = client.post("/api/tags", json={"name": "日常"}).json()["id"]
    _save_beat(client, daily)
    annoying = {**BEAT, "surface": "annoying", "headword": "annoying", "meaning_ja": "うざい"}
    created = client.post(
        "/api/entries",
        json={
            "type": "word",
            "japanese_text": "むかつく",
            "expressions": [
                {
                    "english_text": "annoying",
                    "formality": "casual",
                    "source": "ai",
                    "vocabulary": [annoying],
                }
            ],
        },
    ).json()
    client.delete(f"/api/entries/{created['id']}")  # the word stays in the book
    exported = client.get("/api/wordbook/export").json()
    for entry in client.get("/api/entries").json()["items"]:
        client.delete(f"/api/entries/{entry['id']}")
    for item in client.get("/api/vocab", params={"page_size": 100}).json()["items"]:
        client.delete(f"/api/vocab/{item['id']}")

    client.post("/api/wordbook/import", json=exported)

    again = client.get("/api/wordbook/export").json()
    assert again["words"] == exported["words"]
    assert _word(client, "annoying")["meanings"][0]["meaning_ja"] == "うざい"
    [phrase] = _word(client, "beat")["occurrences"]
    assert phrase["meaning_ja"] == "疲れ切った"


def test_import_adds_to_words_already_in_the_book_without_overriding_levels(
    client: TestClient,
) -> None:
    daily = client.post("/api/tags", json={"name": "日常"}).json()["id"]
    _save_beat(client, daily)
    word = {
        "kind": "word",
        "headword": "beat",
        "cefr": "C1",
        "meanings": [{"meaning_ja": "打つ", "part_of_speech": "verb"}],
        "tags": ["スポーツ"],
    }

    response = client.post(
        "/api/wordbook/import", json={"version": 1, "entries": [], "words": [word]}
    )

    assert response.status_code == 200
    beat = _word(client, "beat")
    assert beat["cefr"] == "B2"
    assert [m["meaning_ja"] for m in beat["meanings"]] == ["疲れ切った", "打つ"]
    assert {t["name"] for t in beat["tags"]} == {"日常", "スポーツ"}
