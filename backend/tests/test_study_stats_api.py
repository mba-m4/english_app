from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import StudyItem, StudyLog
from tests.study_helpers import seed_feelings, study_items

pytestmark = pytest.mark.usefixtures("fixed_today")


def log(item: StudyItem, result: str, answered_at: datetime) -> None:
    item.logs.append(StudyLog(result=result, quiz_type="ja_to_en", answered_at=answered_at))


def test_stats_are_empty_before_any_review(client: TestClient) -> None:
    seed_feelings(client)

    assert client.get("/api/study/stats").json() == {
        "total_reviews": 0,
        "reviews_today": 0,
        "accuracy": None,
        "streak_days": 0,
        "mastered_ratio": 0.0,
        "weak_words": [],
    }


def test_stats_summarise_logs_in_local_days(client: TestClient, db_session: Session) -> None:
    seed_feelings(client)
    items = study_items(client, db_session)
    sleepy, beat = items["sleepy"], items["beat"]
    log(sleepy, "correct", datetime(2026, 10, 9, 16))  # 10/10 01:00 in Tokyo
    log(beat, "incorrect", datetime(2026, 10, 10, 2))
    log(beat, "skip", datetime(2026, 10, 9, 2))  # 10/9
    log(sleepy, "incorrect", datetime(2026, 10, 8, 2))  # 10/8
    # Remembered: a long interval, reviewed today.
    beat.repetitions, beat.interval_days = 4, 30
    beat.last_reviewed_at = datetime(2026, 10, 10, 2)
    db_session.commit()

    body = client.get("/api/study/stats").json()

    assert body["total_reviews"] == 4
    assert body["reviews_today"] == 2
    assert body["accuracy"] == 0.25
    assert body["streak_days"] == 3
    assert body["mastered_ratio"] == 0.25
    assert body["weak_words"] == [
        {
            "study_item_id": beat.id,
            "vocab_id": beat.vocab_item_id,
            "headword": "beat",
            "meaning_ja": "くたくたの",
            "miss_count": 2,
        },
        {
            "study_item_id": sleepy.id,
            "vocab_id": sleepy.vocab_item_id,
            "headword": "sleepy",
            "meaning_ja": "眠い",
            "miss_count": 1,
        },
    ]


def test_streak_still_counts_when_today_has_no_reviews_yet(
    client: TestClient, db_session: Session
) -> None:
    seed_feelings(client)
    sleepy = study_items(client, db_session)["sleepy"]
    log(sleepy, "correct", datetime(2026, 10, 9, 2))
    log(sleepy, "correct", datetime(2026, 10, 8, 2))
    db_session.commit()

    assert client.get("/api/study/stats").json()["streak_days"] == 2
