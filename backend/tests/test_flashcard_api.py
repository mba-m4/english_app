from collections.abc import Generator
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.clock import get_today
from app.main import app
from tests.test_study_api import _entry, _first_item

TODAY = date(2026, 10, 10)


@pytest.fixture(autouse=True)
def fixed_today() -> Generator[None, None, None]:
    app.dependency_overrides[get_today] = lambda: TODAY
    yield
    app.dependency_overrides.pop(get_today, None)


def test_flashcard_session_shows_the_japanese_with_the_answer_for_the_back(
    client: TestClient,
) -> None:
    _entry(client, "疲れた", "I'm tired.")

    items = client.post("/api/study/session", json={"quiz_type": "flashcard"}).json()["items"]

    assert items[0]["prompt"] == "疲れた"
    assert items[0]["answer"] == "I'm tired."
    assert items[0]["choices"] == []


def test_other_quiz_types_do_not_reveal_the_answer(client: TestClient) -> None:
    _entry(client, "疲れた", "I'm tired.")

    items = client.post("/api/study/session", json={"quiz_type": "ja_to_en"}).json()["items"]

    assert items[0]["answer"] is None


@pytest.mark.parametrize(
    ("grade", "result", "interval_days", "ease_factor"),
    [
        ("again", "incorrect", 1, 2.18),
        ("hard", "correct", 1, 2.36),
        ("good", "correct", 1, 2.5),
        ("easy", "correct", 1, 2.6),
    ],
)
def test_flashcard_self_grade_drives_the_schedule(
    client: TestClient,
    db_session: Session,
    grade: str,
    result: str,
    interval_days: int,
    ease_factor: float,
) -> None:
    _entry(client, "疲れた", "I'm tired.")
    item = _first_item(client, db_session)

    body = client.post(
        f"/api/study/{item.id}/review",
        json={"quiz_type": "flashcard", "self_grade": grade, "response_time_ms": 900},
    ).json()

    assert body["result"] == result
    assert body["interval_days"] == interval_days
    db_session.refresh(item)
    assert item.ease_factor == pytest.approx(ease_factor)
    assert item.logs[0].quiz_type == "flashcard"


def test_flashcard_review_requires_a_self_grade(client: TestClient, db_session: Session) -> None:
    _entry(client, "疲れた", "I'm tired.")
    item = _first_item(client, db_session)

    response = client.post(f"/api/study/{item.id}/review", json={"quiz_type": "flashcard"})

    assert response.status_code == 422


def test_other_quiz_types_cannot_be_self_graded(client: TestClient, db_session: Session) -> None:
    _entry(client, "疲れた", "I'm tired.")
    item = _first_item(client, db_session)

    response = client.post(
        f"/api/study/{item.id}/review",
        json={"quiz_type": "ja_to_en", "selected_answer": "wrong", "self_grade": "easy"},
    )

    assert response.status_code == 422
