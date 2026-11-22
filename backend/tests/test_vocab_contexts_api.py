from fastapi.testclient import TestClient

FREAK_OUT = {
    "kind": "idiom",
    "headword": "Freak out",
    "meaning_ja": "パニックになる",
    "part_of_speech": "句動詞",
    "cefr": "B2",
    "example_sentence": "I totally freaked out when I saw the bill.",
    "example_translation": "請求書を見て完全にパニクった。",
}


def test_registers_a_word_with_the_sentence_it_came_from(client: TestClient) -> None:
    response = client.post("/api/vocab", json=FREAK_OUT)

    assert response.status_code == 201
    word = response.json()
    assert word["headword"] == "freak out"
    assert word["kind"] == "idiom"
    assert word["cefr"] == "B2"
    assert [m["meaning_ja"] for m in word["meanings"]] == ["パニックになる"]
    assert word["contexts"] == [
        {
            "english_sentence": "I totally freaked out when I saw the bill.",
            "japanese_translation": "請求書を見て完全にパニクった。",
            "source": "mcp",
            "conversation_id": None,
        }
    ]
    assert client.get(f"/api/vocab/{word['id']}").json()["contexts"] == word["contexts"]
    assert word["recall_state"] == "new"


def test_a_known_word_gets_the_new_meaning_and_sentence_but_is_not_duplicated(
    client: TestClient,
) -> None:
    first = client.post("/api/vocab", json=FREAK_OUT).json()
    again = client.post(
        "/api/vocab",
        json={
            **FREAK_OUT,
            "meaning_ja": "かんかんに怒る",
            "cefr": "C1",
            "example_sentence": "My boss freaked out at me.",
            "example_translation": "上司にキレられた。",
        },
    ).json()

    assert again["id"] == first["id"]
    assert [m["meaning_ja"] for m in again["meanings"]] == ["パニックになる", "かんかんに怒る"]
    # A level already judged is kept.
    assert again["cefr"] == "B2"
    assert len(again["contexts"]) == 2
    assert client.get("/api/vocab").json()["total"] == 1


def test_the_same_sentence_is_kept_once(client: TestClient) -> None:
    client.post("/api/vocab", json=FREAK_OUT)
    word = client.post("/api/vocab", json=FREAK_OUT).json()

    assert len(word["contexts"]) == 1
    assert len(word["meanings"]) == 1


def test_a_word_without_a_sentence_or_level_is_fine(client: TestClient) -> None:
    word = client.post(
        "/api/vocab", json={"kind": "word", "headword": "grab", "meaning_ja": "さっと取る"}
    ).json()

    assert word["cefr"] is None
    assert word["contexts"] == []


def test_rejects_a_blank_headword(client: TestClient) -> None:
    response = client.post("/api/vocab", json={**FREAK_OUT, "headword": "  "})

    assert response.status_code == 422
