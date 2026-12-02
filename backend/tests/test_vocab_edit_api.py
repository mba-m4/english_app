from typing import Any

from fastapi.testclient import TestClient


def _register(client: TestClient, headword: str, meaning: str, **extra: Any) -> Any:
    body = {"kind": "word", "headword": headword, "meaning_ja": meaning, **extra}
    return client.post("/api/vocab", json=body).json()


def test_a_misspelt_headword_and_its_kind_can_be_fixed(client: TestClient) -> None:
    word = _register(client, "grabb", "さっと取る")

    fixed = client.patch(f"/api/vocab/{word['id']}", json={"headword": " grab ", "kind": "idiom"})

    assert fixed.status_code == 200
    assert fixed.json()["headword"] == "grab"
    assert fixed.json()["kind"] == "idiom"


def test_renaming_onto_another_word_is_refused(client: TestClient) -> None:
    grab = _register(client, "grab", "さっと取る")
    typo = _register(client, "grabb", "つかむ")

    response = client.patch(f"/api/vocab/{typo['id']}", json={"headword": "Grab"})

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "VOCAB_ALREADY_EXISTS"
    assert error["details"]["vocab_id"] == grab["id"]


def test_a_blank_headword_is_rejected(client: TestClient) -> None:
    word = _register(client, "grab", "さっと取る")

    assert client.patch(f"/api/vocab/{word['id']}", json={"headword": " "}).status_code == 422


def test_a_meaning_can_be_corrected(client: TestClient) -> None:
    word = _register(client, "annoying", "うっとうしい", part_of_speech="形容詞")
    meaning_id = word["meanings"][0]["id"]

    response = client.patch(
        f"/api/vocab/{word['id']}/meanings/{meaning_id}",
        json={"meaning_ja": "イライラさせる", "part_of_speech": "adjective"},
    )

    assert response.status_code == 200
    assert response.json()["meanings"] == [
        {"id": meaning_id, "meaning_ja": "イライラさせる", "part_of_speech": "形容詞"}
    ]


def test_a_wrong_meaning_can_be_removed_but_not_the_last_one(client: TestClient) -> None:
    word = _register(client, "annoying", "うっとうしい", part_of_speech="形容詞")
    word = _register(client, "annoying", "面倒なこと", part_of_speech="名詞")
    right, wrong = word["meanings"]

    assert client.delete(f"/api/vocab/{word['id']}/meanings/{wrong['id']}").status_code == 204
    assert [m["id"] for m in client.get(f"/api/vocab/{word['id']}").json()["meanings"]] == [
        right["id"]
    ]

    last = client.delete(f"/api/vocab/{word['id']}/meanings/{right['id']}")
    assert last.status_code == 409
    assert last.json()["error"]["code"] == "LAST_MEANING"


def test_a_meaning_of_another_word_is_not_found(client: TestClient) -> None:
    grab = _register(client, "grab", "さっと取る")
    tired = _register(client, "tired", "疲れた")

    response = client.delete(f"/api/vocab/{grab['id']}/meanings/{tired['meanings'][0]['id']}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "MEANING_NOT_FOUND"


def test_a_wrong_example_sentence_can_be_removed(client: TestClient) -> None:
    word = _register(
        client,
        "grab",
        "さっと取る",
        example_sentence="I'll grab lunch.",
        example_translation="昼ごはん買ってくる。",
    )
    [context] = word["contexts"]

    assert client.delete(f"/api/vocab/{word['id']}/contexts/{context['id']}").status_code == 204
    assert client.get(f"/api/vocab/{word['id']}").json()["contexts"] == []
    missing = client.delete(f"/api/vocab/{word['id']}/contexts/{context['id']}")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "CONTEXT_NOT_FOUND"
