from collections.abc import Generator
from datetime import date, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import get_today
from app.main import app
from app.models import StudyItem, StudyLog

TODAY = date(2026, 10, 10)
REVIEW_SCHEDULE_FIELDS = (
    "study_item_id",
    "result",
    "correct_answer",
    "interval_days",
    "due_date",
    "status",
)


@pytest.fixture(autouse=True)
def fixed_today() -> Generator[None, None, None]:
    app.dependency_overrides[get_today] = lambda: TODAY
    yield
    app.dependency_overrides.pop(get_today, None)


def _entry(client: TestClient, japanese_text: str, *english_texts: str) -> dict[str, Any]:
    body = {
        "type": "phrase",
        "japanese_text": japanese_text,
        "expressions": [
            {"english_text": t, "formality": "casual", "source": "ai"} for t in english_texts
        ],
    }
    entry: dict[str, Any] = client.post("/api/entries", json=body).json()
    return entry


def test_overview_creates_study_items_for_every_expression(
    client: TestClient, db_session: Session
) -> None:
    _entry(client, "疲れた", "I'm tired.", "I'm beat.")
    _entry(client, "むかつく", "He's so annoying.")

    response = client.get("/api/study/overview")

    assert response.status_code == 200
    assert response.json() == {
        "total": 3,
        "due_count": 0,
        "status_counts": {"new": 3, "weak": 0, "learning": 0, "almost": 0, "mastered": 0},
        "reviews_today": 0,
        "daily_goal": 20,
        "time_limit_seconds": None,
    }
    items = db_session.scalars(select(StudyItem)).all()
    assert len(items) == 3
    assert {i.due_date for i in items} == {TODAY}


def test_overview_counts_reviewed_items_due_today_or_earlier(
    client: TestClient, db_session: Session
) -> None:
    _entry(client, "疲れた", "I'm tired.", "I'm beat.", "I'm exhausted.")
    client.get("/api/study/overview")
    overdue, later, _new = db_session.scalars(select(StudyItem).order_by(StudyItem.id)).all()
    overdue.repetitions, overdue.interval_days, overdue.due_date = 1, 1, date(2026, 10, 9)
    later.repetitions, later.interval_days, later.due_date = 3, 8, date(2026, 10, 15)
    db_session.commit()

    body = client.get("/api/study/overview").json()

    assert body["due_count"] == 1
    assert body["status_counts"] == {
        "new": 1,
        "weak": 1,
        "learning": 0,
        "almost": 1,
        "mastered": 0,
    }


def test_overview_reports_progress_toward_the_daily_goal(
    client: TestClient, db_session: Session
) -> None:
    _entry(client, "疲れた", "I'm tired.")
    client.patch("/api/settings", json={"daily_goal": 5})
    client.get("/api/study/overview")
    item = db_session.scalars(select(StudyItem)).one()
    # answered_at is naive UTC; "today" is 2026-10-10 in Asia/Tokyo.
    for answered_at in (
        datetime(2026, 10, 9, 14, 0),  # 23:00 JST on the 9th
        datetime(2026, 10, 9, 16, 0),  # 01:00 JST on the 10th
        datetime(2026, 10, 10, 1, 0),
    ):
        db_session.add(
            StudyLog(
                study_item_id=item.id,
                result="correct",
                quiz_type="ja_to_en",
                answered_at=answered_at,
            )
        )
    db_session.commit()

    body = client.get("/api/study/overview").json()

    assert body["reviews_today"] == 2
    assert body["daily_goal"] == 5


def test_overview_reports_the_time_limit_setting(client: TestClient) -> None:
    client.patch("/api/settings", json={"time_limit_seconds": 7})

    assert client.get("/api/study/overview").json()["time_limit_seconds"] == 7


def _seed(client: TestClient) -> None:
    _entry(client, "疲れた", "I'm tired.", "I'm beat.")
    _entry(client, "むかつく", "He's so annoying.")
    _entry(client, "おなかすいた", "I'm starving.")
    _entry(client, "眠い", "I'm sleepy.")
    _entry(client, "最高", "This is awesome.")


def _items_by_text(db: Session) -> dict[str, StudyItem]:
    return {i.expression.english_text: i for i in db.scalars(select(StudyItem)).all()}


def test_session_ja_to_en_offers_the_answer_among_other_entries_expressions(
    client: TestClient,
) -> None:
    _seed(client)

    response = client.post("/api/study/session", json={"limit": 50})

    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 6
    tired = next(i for i in items if "I'm tired." in i["choices"] and i["prompt"] == "疲れた")
    assert tired["quiz_type"] == "ja_to_en"
    assert tired["status"] == "new"
    assert len(tired["choices"]) == 4
    assert len(set(tired["choices"])) == 4
    # The entry's other expression is also a correct translation, so it is never a distractor.
    assert "I'm beat." not in tired["choices"]


def test_session_en_to_ja_asks_for_the_japanese(client: TestClient) -> None:
    _seed(client)

    items = client.post("/api/study/session", json={"limit": 50, "quiz_type": "en_to_ja"}).json()[
        "items"
    ]

    starving = next(i for i in items if i["prompt"] == "I'm starving.")
    assert "おなかすいた" in starving["choices"]
    assert len(starving["choices"]) == 4
    assert starving["choices"].count("疲れた") <= 1


def test_session_offers_fewer_choices_when_there_are_few_entries(client: TestClient) -> None:
    _entry(client, "疲れた", "I'm tired.")
    _entry(client, "むかつく", "He's so annoying.")

    items = client.post("/api/study/session", json={}).json()["items"]

    assert sorted(items[0]["choices"]) == sorted(["I'm tired.", "He's so annoying."])


def test_session_puts_due_reviews_first_then_new_then_not_yet_due(
    client: TestClient, db_session: Session
) -> None:
    _seed(client)
    client.get("/api/study/overview")
    by_text = _items_by_text(db_session)
    for text, due in (("I'm starving.", date(2026, 10, 20)), ("I'm sleepy.", date(2026, 10, 9))):
        by_text[text].repetitions, by_text[text].interval_days = 2, 3
        by_text[text].due_date = due
    db_session.commit()

    items = client.post("/api/study/session", json={"limit": 50}).json()["items"]

    prompts = [i["prompt"] for i in items]
    assert prompts[0] == "眠い"
    assert prompts[-1] == "おなかすいた"


def test_session_filters_by_status_and_respects_limit(
    client: TestClient, db_session: Session
) -> None:
    _seed(client)
    client.get("/api/study/overview")
    by_text = _items_by_text(db_session)
    by_text["I'm sleepy."].repetitions, by_text["I'm sleepy."].interval_days = 1, 1
    db_session.commit()

    weak = client.post("/api/study/session", json={"status": "weak"}).json()["items"]
    limited = client.post("/api/study/session", json={"limit": 2}).json()["items"]

    assert [i["prompt"] for i in weak] == ["眠い"]
    assert len(limited) == 2


def test_session_rejects_unknown_status_and_bad_limit(client: TestClient) -> None:
    for payload in ({"status": "lost"}, {"limit": 0}, {"limit": 101}, {"quiz_type": "x"}):
        assert client.post("/api/study/session", json=payload).status_code == 422, payload


def _first_item(client: TestClient, db: Session) -> StudyItem:
    client.get("/api/study/overview")
    return db.scalars(select(StudyItem).order_by(StudyItem.id)).first()  # type: ignore[return-value]


def test_review_correct_answer_advances_schedule_and_logs(
    client: TestClient, db_session: Session
) -> None:
    _entry(client, "疲れた", "I'm tired.")
    item = _first_item(client, db_session)

    response = client.post(
        f"/api/study/{item.id}/review",
        json={"quiz_type": "ja_to_en", "selected_answer": "I'm tired.", "response_time_ms": 2000},
    )

    assert response.status_code == 200
    body = response.json()
    assert {k: body[k] for k in REVIEW_SCHEDULE_FIELDS} == {
        "study_item_id": item.id,
        "result": "correct",
        "correct_answer": "I'm tired.",
        "interval_days": 1,
        "due_date": "2026-10-11",
        "status": "weak",
    }
    db_session.refresh(item)
    assert (item.repetitions, item.interval_days) == (1, 1)
    assert item.ease_factor == pytest.approx(2.6)
    assert item.last_reviewed_at is not None
    assert [(log.result, log.response_time_ms) for log in item.logs] == [("correct", 2000)]


def test_review_wrong_answer_resets_and_reports_the_correct_one(
    client: TestClient, db_session: Session
) -> None:
    _entry(client, "疲れた", "I'm tired.")
    item = _first_item(client, db_session)
    item.repetitions, item.interval_days = 4, 20
    db_session.commit()

    body = client.post(
        f"/api/study/{item.id}/review",
        json={"quiz_type": "en_to_ja", "selected_answer": "眠い"},
    ).json()

    assert body["result"] == "incorrect"
    assert body["correct_answer"] == "疲れた"
    assert (body["interval_days"], body["status"]) == (1, "weak")


def test_review_without_answer_counts_as_skip(client: TestClient, db_session: Session) -> None:
    _entry(client, "疲れた", "I'm tired.")
    item = _first_item(client, db_session)

    body = client.post(
        f"/api/study/{item.id}/review", json={"quiz_type": "ja_to_en", "selected_answer": None}
    ).json()

    assert body["result"] == "skip"
    db_session.refresh(item)
    assert item.logs[0].result == "skip"


def test_review_missing_item_returns_study_item_not_found(client: TestClient) -> None:
    response = client.post("/api/study/999/review", json={"quiz_type": "ja_to_en"})

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "STUDY_ITEM_NOT_FOUND"


def _tag(client: TestClient, name: str, *entry_ids: int) -> int:
    tag_id: int = client.post("/api/tags", json={"name": name}).json()["id"]
    for entry_id in entry_ids:
        client.patch(f"/api/entries/{entry_id}", json={"tag_ids": [tag_id]})
    return tag_id


def test_session_can_be_limited_to_one_tag(client: TestClient) -> None:
    tired = _entry(client, "疲れた", "I'm tired.", "I'm beat.")
    _entry(client, "むかつく", "He's so annoying.")
    sleepy = _entry(client, "眠い", "I'm sleepy.")
    feelings = _tag(client, "体調", tired["id"], sleepy["id"])

    items = client.post("/api/study/session", json={"tag_id": feelings}).json()["items"]

    assert sorted(i["prompt"] for i in items) == ["疲れた", "疲れた", "眠い"]
    # Wrong choices may still come from entries outside the tag.
    choices = {c for i in items for c in i["choices"]}
    assert "He's so annoying." in choices


def test_overview_can_be_limited_to_one_tag(client: TestClient) -> None:
    tired = _entry(client, "疲れた", "I'm tired.", "I'm beat.")
    _entry(client, "むかつく", "He's so annoying.")
    tag_id = _tag(client, "体調", tired["id"])

    body = client.get("/api/study/overview", params={"tag_id": tag_id}).json()

    assert body["total"] == 2
    assert body["status_counts"]["new"] == 2


def test_session_with_unknown_tag_returns_tag_not_found(client: TestClient) -> None:
    response = client.post("/api/study/session", json={"tag_id": 999})

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "TAG_NOT_FOUND"


def test_session_typing_quiz_asks_for_the_english_without_choices(client: TestClient) -> None:
    _entry(client, "疲れた", "I'm tired.")
    _entry(client, "むかつく", "He's so annoying.")

    response = client.post("/api/study/session", json={"limit": 50, "quiz_type": "ja_to_en_input"})

    assert response.status_code == 200
    items = response.json()["items"]
    assert {i["prompt"] for i in items} == {"疲れた", "むかつく"}
    assert all(i["quiz_type"] == "ja_to_en_input" and i["choices"] == [] for i in items)


def test_review_typed_answer_is_graded_leniently(client: TestClient, db_session: Session) -> None:
    _entry(client, "疲れた", "I'm tired.")
    item = _first_item(client, db_session)

    body = client.post(
        f"/api/study/{item.id}/review",
        json={"quiz_type": "ja_to_en_input", "selected_answer": " i’m TIRED "},
    ).json()

    assert body["result"] == "correct"
    assert body["correct_answer"] == "I'm tired."
    db_session.refresh(item)
    assert item.logs[0].quiz_type == "ja_to_en_input"


def test_review_typed_answer_accepts_another_expression_of_the_same_entry(
    client: TestClient, db_session: Session
) -> None:
    _entry(client, "疲れた", "I'm tired.", "I'm beat.")
    item = _first_item(client, db_session)

    body = client.post(
        f"/api/study/{item.id}/review",
        json={"quiz_type": "ja_to_en_input", "selected_answer": "I'm beat"},
    ).json()

    assert body["result"] == "correct"
    assert body["correct_answer"] == item.expression.english_text


def test_review_wrong_typed_answer_is_incorrect(client: TestClient, db_session: Session) -> None:
    _entry(client, "疲れた", "I'm tired.")
    item = _first_item(client, db_session)

    body = client.post(
        f"/api/study/{item.id}/review",
        json={"quiz_type": "ja_to_en_input", "selected_answer": "I'm sleepy."},
    ).json()

    assert body["result"] == "incorrect"
    assert body["correct_answer"] == "I'm tired."


def test_review_explains_the_studied_expression(client: TestClient, db_session: Session) -> None:
    body = {
        "type": "phrase",
        "japanese_text": "疲れた",
        "expressions": [
            {
                "english_text": "I'm beat.",
                "formality": "casual",
                "nuance": "くだけた「もうクタクタ」",
                "source": "ai",
                "example_sentences": [
                    {
                        "english_sentence": "I'm beat. Let's order pizza.",
                        "japanese_translation": "クタクタ。ピザ頼もう",
                    }
                ],
            }
        ],
    }
    entry_id = client.post("/api/entries", json=body).json()["id"]
    item = _first_item(client, db_session)

    review = client.post(
        f"/api/study/{item.id}/review", json={"quiz_type": "en_to_ja", "selected_answer": "疲れた"}
    ).json()

    assert review["entry_id"] == entry_id
    assert review["japanese_text"] == "疲れた"
    explained = review["expression"]
    assert explained["english_text"] == "I'm beat."
    assert explained["formality"] == "casual"
    assert explained["nuance"] == "くだけた「もうクタクタ」"
    assert explained["example_sentences"][0]["english_sentence"] == "I'm beat. Let's order pizza."


def test_speaking_quiz_is_asked_and_graded_like_the_typing_quiz(
    client: TestClient, db_session: Session
) -> None:
    _entry(client, "疲れた", "I'm tired.", "I'm beat.")
    item = _first_item(client, db_session)

    items = client.post("/api/study/session", json={"quiz_type": "speaking"}).json()["items"]
    assert items[0]["prompt"] == "疲れた"
    assert items[0]["choices"] == []
    assert items[0]["answer"] is None

    body = client.post(
        f"/api/study/{item.id}/review",
        json={"quiz_type": "speaking", "selected_answer": "i'm beat"},
    ).json()

    assert body["result"] == "correct"
    db_session.refresh(item)
    assert item.logs[0].quiz_type == "speaking"
