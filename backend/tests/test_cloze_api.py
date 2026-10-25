import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.study_service import cloze_of
from tests.study_helpers import save, study_items, vocab

pytestmark = pytest.mark.usefixtures("fixed_today")


def test_cloze_blanks_the_word_inside_a_phrase() -> None:
    assert cloze_of("exhausted", [("I'm exhausted.", "疲れた")]) == ("I'm _____.", "疲れた")


def test_cloze_matches_whole_words_case_insensitively() -> None:
    assert cloze_of("call it a day", [("Let's Call it a day.", "帰ろう")]) == (
        "Let's _____.",
        "帰ろう",
    )
    assert cloze_of("it", [("Hit me.", "x")]) is None


def test_cloze_session_blanks_the_word_in_the_phrase_it_came_from(client: TestClient) -> None:
    save(client, "疲れた", "I'm exhausted.", vocab("exhausted", "疲れ切った", "B1"))
    save(client, "おなかすいた", "I'm hungry.", vocab("hungry", "おなかがすいた"))
    # The phrase has "getting", not the headword "get", so it cannot be blanked.
    save(
        client,
        "むかつく",
        "He's getting on my nerves.",
        vocab("get", "〜になる", surface="getting"),
    )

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
