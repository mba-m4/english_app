from collections.abc import Generator
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import get_today
from app.main import app
from app.models import StudyItem

TODAY = date(2026, 10, 10)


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
