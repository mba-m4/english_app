from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.study_helpers import seed_feelings, study_items
from tests.test_study_stats_api import log

pytestmark = pytest.mark.usefixtures("fixed_today")


def test_calendar_counts_reviews_per_local_day_for_twelve_weeks(
    client: TestClient, db_session: Session
) -> None:
    seed_feelings(client)
    sleepy = study_items(client, db_session)["sleepy"]
    log(sleepy, "correct", datetime(2026, 10, 9, 16))  # 10/10 01:00 in Tokyo
    log(sleepy, "incorrect", datetime(2026, 10, 10, 2))
    log(sleepy, "correct", datetime(2026, 10, 8, 3))
    log(sleepy, "correct", datetime(2026, 7, 1, 3))  # before the window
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
    seed_feelings(client)
    items = study_items(client, db_session)
    sleepy, beat = items["sleepy"], items["beat"]
    sleepy.repetitions, sleepy.interval_days, sleepy.due_date = 1, 1, date(2026, 10, 7)
    sleepy.last_reviewed_at = datetime(2026, 10, 6, 3)
    beat.repetitions, beat.interval_days, beat.due_date = 2, 3, date(2026, 10, 13)
    beat.last_reviewed_at = datetime(2026, 10, 10, 3)
    db_session.commit()

    forecast = client.get("/api/study/calendar").json()["forecast"]

    assert len(forecast) == 14
    assert forecast[0] == {"date": "2026-10-10", "due": 1}  # overdue counts as today
    assert forecast[3] == {"date": "2026-10-13", "due": 1}
    assert sum(d["due"] for d in forecast) == 2


def test_never_studied_words_are_not_forecast(client: TestClient) -> None:
    seed_feelings(client)

    forecast = client.get("/api/study/calendar").json()["forecast"]

    assert sum(d["due"] for d in forecast) == 0
