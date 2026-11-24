from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.study_helpers import save, seed_feelings, study_items, vocab

pytestmark = pytest.mark.usefixtures("fixed_today")


def _headwords(column: list[dict[str, object]]) -> list[object]:
    return [card["headword"] for card in column]


def test_board_lists_every_word_and_places_it_by_estimated_recall(
    client: TestClient, db_session: Session
) -> None:
    seed_feelings(client)
    items = study_items(client, db_session)
    # Remembered: long interval, reviewed recently.
    items["sleepy"].repetitions, items["sleepy"].interval_days = 4, 30
    items["sleepy"].last_reviewed_at = datetime(2026, 10, 5, 3)
    items["sleepy"].due_date = date(2026, 11, 4)
    # Learning: short interval, still fresh.
    items["hungry"].repetitions, items["hungry"].interval_days = 2, 3
    items["hungry"].last_reviewed_at = datetime(2026, 10, 9, 3)
    items["hungry"].due_date = date(2026, 10, 12)
    db_session.commit()

    columns = client.get("/api/study/board").json()["columns"]

    assert _headwords(columns["remembered"]) == ["sleepy"]
    assert _headwords(columns["learning"]) == ["hungry"]
    # Never studied, including words without a meaning yet ("I", "be").
    assert set(_headwords(columns["new"])) == {"exhausted", "beat", "I", "be"}
    assert columns["forgotten"] == []


def test_board_cards_show_the_word_level_meaning_and_recall(
    client: TestClient, db_session: Session
) -> None:
    seed_feelings(client)
    hungry = study_items(client, db_session)["hungry"]
    hungry.repetitions, hungry.interval_days = 2, 3
    hungry.last_reviewed_at = datetime(2026, 10, 9, 3)
    hungry.due_date = date(2026, 10, 12)
    db_session.commit()

    [card] = client.get("/api/study/board").json()["columns"]["learning"]

    assert card == {
        "vocab_id": hungry.vocab_item_id,
        "kind": "word",
        "headword": "hungry",
        "cefr": "A1",
        "meanings": ["おなかがすいた"],
        "retention": pytest.approx(1 / (1 + 1 / 27)),
        "due_date": "2026-10-12",
        "last_studied": None,
        "misses": 0,
        "added_at": card["added_at"],
    }


def test_never_studied_cards_have_no_recall(client: TestClient) -> None:
    save(client, "眠い", "Sleepy.", vocab("sleepy", "眠い"))

    [card] = client.get("/api/study/board").json()["columns"]["new"]

    assert card["retention"] is None
    assert card["due_date"] is None


def test_board_can_be_limited_like_the_tiles(client: TestClient) -> None:
    travel = client.post("/api/tags", json={"name": "旅行"}).json()["id"]
    save(client, "空港", "Airport.", vocab("airport", "空港", "A2"), tag_ids=[travel])
    save(client, "眠い", "Sleepy.", vocab("sleepy", "眠い", "A2"))
    save(
        client,
        "今日はここまで",
        "Let's call it a day.",
        vocab("call it a day", "今日はここまでにする", "B2", "idiom"),
    )

    def headwords(**params: object) -> set[object]:
        columns = client.get("/api/study/board", params=params).json()["columns"]
        return {card["headword"] for column in columns.values() for card in column}

    assert headwords(tag_id=travel) == {"airport"}
    assert headwords(cefr="A2") == {"airport", "sleepy"}
    assert headwords(kind="idiom") == {"call it a day"}
    assert "let" in headwords(cefr="none")


@pytest.mark.parametrize("state", ["remembered", "learning", "forgotten", "new"])
def test_moving_a_card_reschedules_the_word_so_it_stays_in_that_column(
    client: TestClient, db_session: Session, state: str
) -> None:
    seed_feelings(client)
    sleepy = study_items(client, db_session)["sleepy"]

    response = client.put(f"/api/study/board/{sleepy.vocab_item_id}", json={"state": state})

    assert response.status_code == 200
    assert response.json()["headword"] == "sleepy"
    columns = client.get("/api/study/board").json()["columns"]
    assert "sleepy" in _headwords(columns[state])
    # Moving a card is not a quiz answer: no log, so the daily goal is unchanged.
    assert client.get("/api/study/overview").json()["reviews_today"] == 0


def test_a_card_moved_to_remembered_is_not_quizzed_for_three_weeks(
    client: TestClient, db_session: Session
) -> None:
    seed_feelings(client)
    sleepy = study_items(client, db_session)["sleepy"]

    client.put(f"/api/study/board/{sleepy.vocab_item_id}", json={"state": "remembered"})

    db_session.refresh(sleepy)
    assert (sleepy.due_date - date(2026, 10, 10)).days >= 21


def test_a_card_moved_back_to_new_keeps_its_answer_history(
    client: TestClient, db_session: Session
) -> None:
    seed_feelings(client)
    sleepy = study_items(client, db_session)["sleepy"]
    client.post(
        f"/api/study/{sleepy.id}/review",
        json={"quiz_type": "en_to_ja", "selected_answer": "眠い", "response_time_ms": 1000},
    )

    client.put(f"/api/study/board/{sleepy.vocab_item_id}", json={"state": "new"})

    db_session.refresh(sleepy)
    assert (sleepy.repetitions, sleepy.last_reviewed_at) == (0, None)
    assert len(sleepy.logs) == 1


def test_moving_an_unknown_word_or_to_an_unknown_column_fails(client: TestClient) -> None:
    assert client.put("/api/study/board/999", json={"state": "new"}).status_code == 404
    save(client, "眠い", "Sleepy.", vocab("sleepy", "眠い"))
    vocab_id = client.get("/api/vocab").json()["items"][0]["id"]
    assert client.put(f"/api/study/board/{vocab_id}", json={"state": "done"}).status_code == 422


def test_word_detail_shows_its_learning_state(client: TestClient, db_session: Session) -> None:
    seed_feelings(client)
    hungry = study_items(client, db_session)["hungry"]
    vocab_id = hungry.vocab_item_id

    assert client.get(f"/api/vocab/{vocab_id}").json()["recall_state"] == "new"

    client.put(f"/api/study/board/{vocab_id}", json={"state": "learning"})

    assert client.get(f"/api/vocab/{vocab_id}").json()["recall_state"] == "learning"
    patched = client.patch(f"/api/vocab/{vocab_id}", json={"cefr": "A2"}).json()
    assert patched["recall_state"] == "learning"


def test_a_word_never_put_on_the_board_is_new(client: TestClient) -> None:
    seed_feelings(client)
    items = client.get("/api/vocab").json()["items"]
    hungry = next(i for i in items if i["headword"] == "hungry")

    assert client.get(f"/api/vocab/{hungry['id']}").json()["recall_state"] == "new"


def test_cards_carry_what_the_board_sorts_by(client: TestClient, db_session: Session) -> None:
    seed_feelings(client)
    hungry = study_items(client, db_session)["hungry"]
    for selected in ("wrong", None, "hungry"):
        client.post(
            f"/api/study/{hungry.id}/review",
            json={"quiz_type": "ja_to_en", "selected_answer": selected},
        )

    cards = [
        c for column in client.get("/api/study/board").json()["columns"].values() for c in column
    ]
    card = next(c for c in cards if c["headword"] == "hungry")

    # Two misses (a wrong answer and a skip); answered, so it has a last study day.
    assert card["misses"] == 2
    assert card["last_studied"]
    assert card["added_at"]
