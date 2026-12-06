import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.study_helpers import save, study_items, vocab

pytestmark = pytest.mark.usefixtures("fixed_today")


def test_cloze_session_blanks_the_word_in_the_phrase_it_came_from(client: TestClient) -> None:
    save(client, "疲れた", "I'm exhausted.", vocab("exhausted", "疲れ切った", "B1"))
    save(client, "おなかすいた", "I'm hungry.", vocab("hungry", "おなかがすいた"))
    # No sentence of this word has it in any form, so it cannot be blanked.
    save(client, "くたくた", "I'm beat.", vocab("tired", "疲れた"))

    items = client.post("/api/study/session", json={"quiz_type": "cloze"}).json()["items"]

    assert [i["prompt"] for i in items] == ["I'm _____.", "I'm _____."]
    assert {i["hint"] for i in items} == {"疲れた", "おなかすいた"}
    assert {"exhausted", "hungry"} <= set(items[0]["choices"])


def test_cloze_review_grades_the_chosen_word(client: TestClient, db_session: Session) -> None:
    save(client, "疲れた", "I'm exhausted.", vocab("exhausted", "疲れ切った", "B1"))
    item = study_items(client, db_session)["exhausted"]

    body = client.post(
        f"/api/study/{item.id}/review", json={"quiz_type": "cloze", "selected_answer": "exhausted"}
    ).json()

    assert body["result"] == "correct"


def test_japanese_prompts_carry_an_example_with_the_answer_blanked(client: TestClient) -> None:
    save(client, "疲れた", "I'm exhausted.", vocab("exhausted", "疲れ切った", "B1"))

    for quiz_type in ("ja_to_en", "ja_to_en_input", "speaking"):
        [item] = client.post("/api/study/session", json={"quiz_type": quiz_type}).json()["items"]
        if item["prompt"] != "疲れ切った":
            continue
        assert item["example"] == "I'm _____."
        assert item["example_translation"] == "疲れた"


def test_a_chat_sentence_can_be_the_example_and_the_cloze(client: TestClient) -> None:
    client.post(
        "/api/vocab",
        json={
            "kind": "word",
            "headword": "dread",
            "meaning_ja": "ひどく嫌がる",
            "cefr": "B2",
            "example_sentence": "I'm dreading the meeting, I really dread Mondays.",
            "example_translation": "会議が憂鬱だ。月曜は本当に嫌だ。",
        },
    )

    [ja] = client.post("/api/study/session", json={"quiz_type": "ja_to_en"}).json()["items"]
    [cloze] = client.post("/api/study/session", json={"quiz_type": "cloze"}).json()["items"]

    assert ja["example"] == "I'm dreading the meeting, I really _____ Mondays."
    assert cloze["prompt"] == ja["example"]
    assert cloze["hint"] == "会議が憂鬱だ。月曜は本当に嫌だ。"


def test_without_a_sentence_there_is_no_example(client: TestClient) -> None:
    client.post("/api/vocab", json={"kind": "word", "headword": "grab", "meaning_ja": "掴む"})

    [item] = client.post("/api/study/session", json={"quiz_type": "ja_to_en"}).json()["items"]

    assert item["example"] is None


def test_an_inflected_word_in_the_ai_example_sentence_is_blanked(client: TestClient) -> None:
    response = client.post(
        "/api/entries",
        json={
            "type": "phrase",
            "japanese_text": "くたくた",
            "tag_ids": [],
            "expressions": [
                {
                    "english_text": "I'm worn out.",
                    "formality": "neutral",
                    "source": "ai",
                    "vocabulary": [vocab("kid", "子ども")],
                    "example_sentences": [
                        {
                            "english_sentence": "Taking care of the kids all day wore me out.",
                            "japanese_translation": "一日中子どもの世話でくたくた。",
                        }
                    ],
                }
            ],
        },
    )
    assert response.status_code == 201, response.text

    [item] = client.post("/api/study/session", json={"quiz_type": "cloze"}).json()["items"]

    assert item["prompt"] == "Taking care of the _____ all day wore me out."
    assert item["hint"] == "一日中子どもの世話でくたくた。"


def test_a_split_idiom_is_asked_with_gaps_in_every_choice(
    client: TestClient, db_session: Session
) -> None:
    save(
        client, "捨てる", "You're throwing that away?", vocab("throw away", "捨てる", kind="idiom")
    )
    save(client, "世話", "I look after him.", vocab("look after", "世話をする", kind="idiom"))
    save(client, "延期", "Let's put it off.", vocab("put off", "延期する", kind="idiom"))
    save(client, "眠い", "I'm sleepy.", vocab("sleepy", "眠い"))

    items = client.post("/api/study/session", json={"quiz_type": "cloze"}).json()["items"]
    [item] = [i for i in items if i["prompt"] == "You're _____ that _____?"]

    assert sorted(item["choices"]) == ["look ___ after", "put ___ off", "throw ___ away"]
    assert set(item["choice_notes"]) == {"look ___ after", "put ___ off"}
    study_id = study_items(client, db_session)["throw away"].id
    body = client.post(
        f"/api/study/{study_id}/review",
        json={"quiz_type": "cloze", "selected_answer": "throw ___ away"},
    ).json()
    assert body["result"] == "correct"
    assert body["correct_answer"] == "throw ___ away"
