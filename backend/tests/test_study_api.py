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
