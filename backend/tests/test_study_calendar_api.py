from collections.abc import Generator
from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.clock import get_today
from app.main import app
from tests.test_study_stats_api import _log, _seed

TODAY = date(2026, 10, 10)


@pytest.fixture(autouse=True)
def fixed_today() -> Generator[None, None, None]:
    app.dependency_overrides[get_today] = lambda: TODAY
    yield
    app.dependency_overrides.pop(get_today, None)


def test_calendar_counts_reviews_per_local_day_for_twelve_weeks(
    client: TestClient, db_session: Session
) -> None:
    items = _seed(client, db_session)
    tired = items["I'm tired."]
    _log(tired, "correct", datetime(2026, 10, 9, 16))  # 10/10 01:00 in Tokyo
    _log(tired, "incorrect", datetime(2026, 10, 10, 2))  # 10/10 11:00
    _log(tired, "correct", datetime(2026, 10, 8, 3))  # 10/8
    _log(tired, "correct", datetime(2026, 7, 1, 3))  # before the window
    db_session.commit()

    days = client.get("/api/study/calendar").json()["days"]

    assert len(days) == 84
    assert days[0]["date"] == "2026-07-19"
    assert days[-1] == {"date": "2026-10-10", "reviews": 2}
    assert days[-3] == {"date": "2026-10-08", "reviews": 1}
    assert sum(d["reviews"] for d in days) == 3


def test_calendar_forecasts_due_reviews_for_two_weeks(
    client: TestClient, db_session: Session
) -> None:
    items = _seed(client, db_session)
    tired, annoying = items["I'm tired."], items["He's so annoying."]
    tired.repetitions, tired.interval_days, tired.due_date = 1, 1, date(2026, 10, 7)  # overdue
    tired.last_reviewed_at = datetime(2026, 10, 6, 3)
    annoying.repetitions, annoying.interval_days, annoying.due_date = 2, 3, date(2026, 10, 13)
    annoying.last_reviewed_at = datetime(2026, 10, 10, 3)
    db_session.commit()

    forecast = client.get("/api/study/calendar").json()["forecast"]

    assert len(forecast) == 14
    assert forecast[0] == {"date": "2026-10-10", "due": 1}  # overdue counts as today
    assert forecast[3] == {"date": "2026-10-13", "due": 1}
    assert sum(d["due"] for d in forecast) == 2


def test_never_studied_items_are_not_forecast(client: TestClient, db_session: Session) -> None:
    _seed(client, db_session)

    forecast = client.get("/api/study/calendar").json()["forecast"]

    assert sum(d["due"] for d in forecast) == 0
