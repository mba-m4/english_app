import random
from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services import study_service
from tests.study_helpers import TODAY, save, seed_feelings, study_items, vocab

pytestmark = pytest.mark.usefixtures("fixed_today")


def _session(client: TestClient, **body: object) -> list[dict[str, object]]:
    response = client.post("/api/study/session", json=body)
    assert response.status_code == 200, response.text
    items: list[dict[str, object]] = response.json()["items"]
    return items


def _asking(items: list[dict[str, object]], prompt: str) -> dict[str, object]:
    """The question about one word; sessions come in random order."""
    return next(i for i in items if i["prompt"] == prompt)


def _review(client: TestClient, item_id: int, **body: object) -> dict[str, object]:
    response = client.post(f"/api/study/{item_id}/review", json=body)
    assert response.status_code == 200, response.text
    result: dict[str, object] = response.json()
    return result


def test_overview_counts_the_words_that_have_a_meaning(
    client: TestClient, db_session: Session
) -> None:
    seed_feelings(client)

    body = client.get("/api/study/overview").json()

    # "I" and "be" were registered too but have no meaning yet, so they are not studied.
    assert body == {
        "total": 4,
        "due_count": 0,
        "status_counts": {"new": 4, "forgotten": 0, "learning": 0, "remembered": 0},
        "reviews_today": 0,
        "daily_goal": 20,
        "time_limit_seconds": None,
        "session_size": 20,
        "auto_explanation": "missed",
    }
    assert {i.due_date for i in study_items(client, db_session).values()} == {TODAY}


def test_overview_counts_reviewed_words_due_today_or_earlier(
    client: TestClient, db_session: Session
) -> None:
    seed_feelings(client)
    items = study_items(client, db_session)
    overdue, later = items["sleepy"], items["hungry"]
    overdue.repetitions, overdue.interval_days, overdue.due_date = 1, 1, date(2026, 10, 9)
    later.repetitions, later.interval_days, later.due_date = 3, 8, date(2026, 10, 15)
    overdue.last_reviewed_at = datetime(2026, 10, 8, 3)
    later.last_reviewed_at = datetime(2026, 10, 7, 3)
    db_session.commit()

    body = client.get("/api/study/overview").json()

    assert body["due_count"] == 1
    assert body["status_counts"]["new"] == 2


def test_overview_and_session_can_be_limited_like_the_tiles(client: TestClient) -> None:
    travel = client.post("/api/tags", json={"name": "旅行"}).json()["id"]
    seed_feelings(client)
    save(
        client,
        "空港どこ？",
        "Where's the airport?",
        vocab("airport", "空港", "A2"),
        tag_ids=[travel],
    )
    save(
        client,
        "今日はここまで",
        "Let's call it a day.",
        vocab("call it a day", "今日はここまでにする", "B2", "idiom"),
    )

    def total(**params: object) -> int:
        count: int = client.get("/api/study/overview", params=params).json()["total"]
        return count

    assert total(tag_id=travel) == 1
    assert total(cefr="A2") == 2  # sleepy, airport
    assert total(kind="idiom") == 1
    assert [i["prompt"] for i in _session(client, quiz_type="en_to_ja", tag_id=travel)] == [
        "airport"
    ]
    assert [i["prompt"] for i in _session(client, quiz_type="en_to_ja", kind="idiom")] == [
        "call it a day"
    ]
    assert len(_session(client, cefr="B2")) == 2  # beat, call it a day


def test_reviews_today_count_every_word_whatever_the_filter(
    client: TestClient, db_session: Session
) -> None:
    travel = client.post("/api/tags", json={"name": "旅行"}).json()["id"]
    seed_feelings(client)
    item = study_items(client, db_session)["sleepy"]
    _review(client, item.id, quiz_type="en_to_ja", selected_answer="眠い")
    db_session.refresh(item)
    item.logs[0].answered_at = datetime(2026, 10, 10, 3)  # today in Tokyo
    db_session.commit()

    body = client.get("/api/study/overview", params={"tag_id": travel}).json()

    assert body["total"] == 0
    assert body["reviews_today"] == 1


def test_unknown_tag_is_tag_not_found(client: TestClient) -> None:
    response = client.post("/api/study/session", json={"tag_id": 999})

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "TAG_NOT_FOUND"


def test_en_to_ja_shows_the_word_and_offers_meanings_of_other_words(client: TestClient) -> None:
    seed_feelings(client)

    items = _session(client, quiz_type="en_to_ja")

    first = _asking(items, "sleepy")
    choices = first["choices"]
    assert isinstance(choices, list)
    assert "眠い" in choices
    assert set(choices) <= {"眠い", "おなかがすいた", "疲れ切った", "くたくたの"}
    assert len(choices) == 4
    assert first["answer"] is None


def test_ja_to_en_shows_the_meaning_and_offers_other_headwords(client: TestClient) -> None:
    seed_feelings(client)

    first = _asking(_session(client, quiz_type="ja_to_en"), "眠い")

    assert set(first["choices"]) == {"sleepy", "hungry", "exhausted", "beat"}  # type: ignore[arg-type]


def test_a_word_with_several_meanings_is_asked_with_all_of_them(client: TestClient) -> None:
    save(client, "勝った", "We beat them.", vocab("beat", "打ち負かす", "A2"))
    save(client, "くたくた", "I'm beat.", vocab("beat", "くたくたの", "B2"))

    (only,) = _session(client, quiz_type="ja_to_en")

    assert only["prompt"] == "打ち負かす／くたくたの"


def test_fewer_choices_when_there_are_few_words(client: TestClient) -> None:
    save(client, "眠い", "I'm sleepy.", vocab("sleepy", "眠い"))
    save(client, "おなかすいた", "I'm hungry.", vocab("hungry", "おなかがすいた"))

    choices = _session(client, quiz_type="en_to_ja")[0]["choices"]

    assert sorted(choices) == ["おなかがすいた", "眠い"]  # type: ignore[type-var]


def test_session_puts_due_reviews_first_then_new_then_not_yet_due(
    client: TestClient, db_session: Session
) -> None:
    seed_feelings(client)
    items = study_items(client, db_session)
    items["beat"].repetitions, items["beat"].interval_days = 1, 1
    items["beat"].due_date = date(2026, 10, 9)
    items["beat"].last_reviewed_at = datetime(2026, 10, 8, 3)
    items["sleepy"].repetitions, items["sleepy"].interval_days = 2, 3
    items["sleepy"].due_date = date(2026, 10, 12)
    items["sleepy"].last_reviewed_at = datetime(2026, 10, 9, 3)
    db_session.commit()

    def picked(limit: int) -> set[object]:
        return {i["prompt"] for i in _session(client, quiz_type="en_to_ja", limit=limit)}

    assert picked(1) == {"beat"}
    assert picked(3) == {"beat", "hungry", "exhausted"}
    assert picked(4) == {"beat", "hungry", "exhausted", "sleepy"}


def test_session_asks_in_random_order_not_registration_order(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    words = ["apple", "bread", "cheese", "dinner", "egg", "fish", "grape", "honey"]
    for word in words:
        save(client, word, f"I like {word}.", vocab(word, f"{word}の意味"))

    orders = set()
    for seed in range(5):
        monkeypatch.setattr(study_service, "_rng", random.Random(seed))
        orders.add(tuple(i["prompt"] for i in _session(client, quiz_type="en_to_ja")))

    assert len(orders) > 1
    assert all(sorted(map(str, order)) == words for order in orders)


def test_session_filters_by_status_and_respects_limit(
    client: TestClient, db_session: Session
) -> None:
    seed_feelings(client)
    items = study_items(client, db_session)
    # Answered wrong today: forgotten.
    items["beat"].repetitions, items["beat"].interval_days = 0, 1
    items["beat"].last_reviewed_at = datetime(2026, 10, 10, 1)
    db_session.commit()

    forgotten = _session(client, quiz_type="en_to_ja", status="forgotten")
    assert [i["prompt"] for i in forgotten] == ["beat"]
    assert len(_session(client, quiz_type="en_to_ja", status="new", limit=2)) == 2


def test_session_rejects_unknown_status_and_bad_limit(client: TestClient) -> None:
    assert client.post("/api/study/session", json={"status": "bogus"}).status_code == 422
    assert client.post("/api/study/session", json={"limit": 0}).status_code == 422


def test_session_items_point_at_the_word(client: TestClient, db_session: Session) -> None:
    seed_feelings(client)
    items = study_items(client, db_session)

    first = _asking(_session(client, quiz_type="en_to_ja"), "sleepy")

    assert first["study_item_id"] == items["sleepy"].id
    assert first["vocab_id"] == items["sleepy"].vocab_item_id
    assert first["status"] == "new"


def test_correct_answer_advances_the_schedule_and_logs(
    client: TestClient, db_session: Session
) -> None:
    seed_feelings(client)
    item = study_items(client, db_session)["sleepy"]

    body = _review(
        client, item.id, quiz_type="en_to_ja", selected_answer="眠い", response_time_ms=2000
    )

    assert body["result"] == "correct"
    assert body["correct_answer"] == "眠い"
    assert body["interval_days"] == 1
    assert body["due_date"] == "2026-10-11"
    assert body["status"] == "learning"
    db_session.refresh(item)
    assert item.repetitions == 1
    assert isinstance(item.last_reviewed_at, datetime)
    assert [(log.result, log.quiz_type) for log in item.logs] == [("correct", "en_to_ja")]


def test_any_meaning_of_the_word_is_correct(client: TestClient, db_session: Session) -> None:
    save(client, "勝った", "We beat them.", vocab("beat", "打ち負かす", "A2"))
    save(client, "くたくた", "I'm beat.", vocab("beat", "くたくたの", "B2"))
    item = study_items(client, db_session)["beat"]

    body = _review(client, item.id, quiz_type="en_to_ja", selected_answer="くたくたの")

    assert body["result"] == "correct"


def test_wrong_answer_resets_and_reports_the_correct_one(
    client: TestClient, db_session: Session
) -> None:
    seed_feelings(client)
    item = study_items(client, db_session)["sleepy"]

    body = _review(client, item.id, quiz_type="ja_to_en", selected_answer="hungry")

    assert body["result"] == "incorrect"
    assert body["correct_answer"] == "sleepy"
    assert body["interval_days"] == 1


def test_no_answer_counts_as_skip(client: TestClient, db_session: Session) -> None:
    seed_feelings(client)
    item = study_items(client, db_session)["sleepy"]

    body = _review(client, item.id, quiz_type="ja_to_en", selected_answer=None)

    assert body["result"] == "skip"


def test_missing_item_is_study_item_not_found(client: TestClient) -> None:
    response = client.post(
        "/api/study/999/review", json={"quiz_type": "ja_to_en", "selected_answer": "x"}
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "STUDY_ITEM_NOT_FOUND"


@pytest.mark.parametrize("quiz_type", ["ja_to_en_input", "speaking"])
def test_typing_and_speaking_ask_the_meaning_and_grade_leniently(
    quiz_type: str, client: TestClient, db_session: Session
) -> None:
    save(
        client,
        "今日はここまで",
        "Let's call it a day.",
        vocab("call it a day", "今日はここまでにする", "B2", "idiom"),
    )
    item = study_items(client, db_session)["call it a day"]

    [asked] = _session(client, quiz_type=quiz_type)
    assert asked["prompt"] == "今日はここまでにする"
    assert asked["choices"] == []
    assert asked["answer"] is None

    assert (
        _review(client, item.id, quiz_type=quiz_type, selected_answer="Call it a day!")["result"]
        == "correct"
    )
    assert (
        _review(client, item.id, quiz_type=quiz_type, selected_answer="call it")["result"]
        == "incorrect"
    )


def test_review_explains_the_word_with_the_phrases_it_came_from(
    client: TestClient, db_session: Session
) -> None:
    entry = save(client, "疲れた", "I'm exhausted.", vocab("exhausted", "疲れ切った", "B1"))
    item = study_items(client, db_session)["exhausted"]

    body = _review(client, item.id, quiz_type="en_to_ja", selected_answer="疲れ切った")

    explained = body["vocab"]
    assert isinstance(explained, dict)
    assert explained["headword"] == "exhausted"
    assert explained["cefr"] == "B1"
    assert [m["meaning_ja"] for m in explained["meanings"]] == ["疲れ切った"]
    [phrase] = explained["occurrences"]
    assert phrase["english_text"] == "I'm exhausted."
    assert phrase["japanese_text"] == "疲れた"
    assert phrase["entry_id"] == entry["id"]


def test_each_wrong_choice_comes_with_what_it_means(client: TestClient) -> None:
    seed_feelings(client)

    ja = _asking(_session(client, quiz_type="ja_to_en"), "眠い")
    en = _asking(_session(client, quiz_type="en_to_ja"), "sleepy")

    assert ja["choice_notes"] == {
        "hungry": "おなかがすいた",
        "exhausted": "疲れ切った",
        "beat": "くたくたの",
    }
    assert en["choice_notes"] == {
        "おなかがすいた": "hungry",
        "疲れ切った": "exhausted",
        "くたくたの": "beat",
    }
