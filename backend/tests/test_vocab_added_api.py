"""Words registered today / this week (Asia/Tokyo days), listed and studied."""

from datetime import datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import VocabItem
from tests.study_helpers import save, vocab


@pytest.fixture(autouse=True)
def _today(fixed_today: None) -> None:
    """TODAY is 2026-10-10 JST, which starts at 2026-10-09 15:00 UTC."""


def _registered_at(db: Session, headword: str, when: datetime) -> None:
    item = db.scalars(select(VocabItem).where(VocabItem.headword == headword)).one()
    item.created_at = when  # naive UTC, as stored
    db.commit()


@pytest.fixture
def seeded(client: TestClient, db_session: Session) -> None:
    save(client, "眠い", "Sleepy.", vocab("sleepy", "眠い"))
    save(client, "おなかすいた", "Hungry.", vocab("hungry", "おなかがすいた"))
    save(client, "疲れた", "Exhausted.", vocab("exhausted", "疲れ切った"))
    _registered_at(db_session, "sleepy", datetime(2026, 10, 9, 15, 0))  # today 0:00 JST
    _registered_at(db_session, "hungry", datetime(2026, 10, 9, 14, 59))  # yesterday
    _registered_at(db_session, "exhausted", datetime(2026, 9, 1))  # last month


def _headwords(client: TestClient, path: str, **params: Any) -> list[str]:
    response = client.get(path, params=params)
    assert response.status_code == 200, response.text
    body = response.json()
    if "items" in body:
        return sorted(i["headword"] for i in body["items"])
    return sorted(c["headword"] for cards in body["columns"].values() for c in cards)


def test_word_list_filters_by_local_registration_day(client: TestClient, seeded: None) -> None:
    assert _headwords(client, "/api/vocab", added="today") == ["sleepy"]
    assert _headwords(client, "/api/vocab", added="week") == ["hungry", "sleepy"]


def test_word_list_rejects_an_unknown_period(client: TestClient) -> None:
    assert client.get("/api/vocab", params={"added": "year"}).status_code == 422


def test_study_overview_counts_only_the_words_of_the_period(
    client: TestClient, seeded: None
) -> None:
    today = client.get("/api/study/overview", params={"added": "today"}).json()
    week = client.get("/api/study/overview", params={"added": "week"}).json()

    assert (today["total"], week["total"]) == (1, 2)


def test_study_session_quizzes_only_todays_words(client: TestClient, seeded: None) -> None:
    response = client.post("/api/study/session", json={"added": "today", "quiz_type": "en_to_ja"})

    assert [i["prompt"] for i in response.json()["items"]] == ["sleepy"]


def test_board_shows_only_the_words_of_the_period(client: TestClient, seeded: None) -> None:
    assert _headwords(client, "/api/study/board", added="today") == ["sleepy"]
