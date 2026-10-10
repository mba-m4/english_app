from collections.abc import Generator
from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import get_today
from app.main import app
from app.models import StudyItem, StudyLog

TODAY = date(2026, 10, 10)


@pytest.fixture(autouse=True)
def fixed_today() -> Generator[None, None, None]:
    app.dependency_overrides[get_today] = lambda: TODAY
    yield
    app.dependency_overrides.pop(get_today, None)


def _seed(client: TestClient, db: Session) -> dict[str, StudyItem]:
    for japanese, english in (("疲れた", "I'm tired."), ("むかつく", "He's so annoying.")):
        client.post(
            "/api/entries",
            json={
                "type": "phrase",
                "japanese_text": japanese,
                "expressions": [{"english_text": english, "formality": "casual", "source": "ai"}],
            },
        )
    client.get("/api/study/overview")
    return {i.expression.english_text: i for i in db.scalars(select(StudyItem)).all()}


def _log(item: StudyItem, result: str, answered_at: datetime) -> None:
    item.logs.append(StudyLog(result=result, quiz_type="ja_to_en", answered_at=answered_at))


def test_stats_are_empty_before_any_review(client: TestClient, db_session: Session) -> None:
    _seed(client, db_session)

    response = client.get("/api/study/stats")

    assert response.status_code == 200
    assert response.json() == {
        "total_reviews": 0,
        "reviews_today": 0,
        "accuracy": None,
        "streak_days": 0,
        "mastered_ratio": 0.0,
        "weak_expressions": [],
    }


def test_stats_summarise_logs_in_local_days(client: TestClient, db_session: Session) -> None:
    items = _seed(client, db_session)
    tired, annoying = items["I'm tired."], items["He's so annoying."]
    # Stored in UTC: 2026-10-09T16:00Z is already 10-10 01:00 in Tokyo.
    _log(tired, "correct", datetime(2026, 10, 9, 16, 0))
    _log(annoying, "incorrect", datetime(2026, 10, 9, 23, 0))
    _log(annoying, "skip", datetime(2026, 10, 9, 1, 0))  # 10-09 in Tokyo
    _log(tired, "correct", datetime(2026, 10, 7, 1, 0))  # 10-07: gap on 10-08 ends the streak
    tired.repetitions, tired.interval_days = 5, 30
    db_session.commit()

    body = client.get("/api/study/stats").json()

    assert body["total_reviews"] == 4
    assert body["reviews_today"] == 2
    assert body["accuracy"] == pytest.approx(0.5)
    assert body["streak_days"] == 2
    assert body["mastered_ratio"] == pytest.approx(0.5)
    assert body["weak_expressions"] == [
        {
            "study_item_id": annoying.id,
            "entry_id": annoying.expression.entry_id,
            "english_text": "He's so annoying.",
            "japanese_text": "むかつく",
            "miss_count": 2,
        }
    ]


def test_streak_still_counts_when_today_has_no_reviews_yet(
    client: TestClient, db_session: Session
) -> None:
    items = _seed(client, db_session)
    _log(items["I'm tired."], "correct", datetime(2026, 10, 9, 1, 0))
    _log(items["I'm tired."], "correct", datetime(2026, 10, 8, 1, 0))
    db_session.commit()

    assert client.get("/api/study/stats").json()["streak_days"] == 2
