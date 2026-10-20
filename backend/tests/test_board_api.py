from collections.abc import Generator
from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import get_today
from app.main import app
from app.models import StudyItem

TODAY = date(2026, 10, 20)


@pytest.fixture(autouse=True)
def fixed_today() -> Generator[None, None, None]:
    app.dependency_overrides[get_today] = lambda: TODAY
    yield
    app.dependency_overrides.pop(get_today, None)


def _entry(client: TestClient, text: str, *english: str, kind: str = "phrase") -> int:
    body = {
        "type": kind,
        "japanese_text": text,
        "expressions": [
            {"english_text": e, "formality": "casual", "source": "ai"} for e in english
        ],
    }
    entry_id: int = client.post("/api/entries", json=body).json()["id"]
    return entry_id


def _item(db: Session, english: str) -> StudyItem:
    items = db.scalars(select(StudyItem)).all()
    return next(i for i in items if i.expression.english_text == english)


def _reviewed(db: Session, english: str, reps: int, interval: int, on: datetime) -> None:
    item = _item(db, english)
    item.repetitions, item.interval_days, item.last_reviewed_at = reps, interval, on
    db.commit()


def _columns(client: TestClient, **params: str | int) -> dict[str, list[str]]:
    body = client.get("/api/study/board", params=params).json()
    return {name: [c["japanese_text"] for c in cards] for name, cards in body["columns"].items()}


def test_board_places_entries_by_their_estimated_recall(
    client: TestClient, db_session: Session
) -> None:
    _entry(client, "おすすめ", "recommendation", kind="word")
    _entry(client, "疲れた", "I'm tired.")
    _entry(client, "それな", "Exactly.")
    _entry(client, "二日酔い", "hangover", kind="word")
    client.get("/api/study/overview")
    # Times are UTC; 2026-10-19T15:00Z is 2026-10-20 00:00 in Tokyo.
    _reviewed(db_session, "I'm tired.", 2, 3, datetime(2026, 10, 18, 3))
    _reviewed(db_session, "Exactly.", 5, 30, datetime(2026, 10, 10, 3))
    _reviewed(db_session, "hangover", 4, 21, datetime(2026, 6, 1, 3))  # long overdue

    assert _columns(client) == {
        "not_yet": ["おすすめ", "二日酔い"],
        "learning": ["疲れた"],
        "remembered": ["それな"],
    }


def test_board_cards_show_the_best_remembered_expression_with_its_recall(
    client: TestClient, db_session: Session
) -> None:
    entry_id = _entry(client, "疲れた", "I'm tired.", "I'm beat.")
    client.get("/api/study/overview")
    _reviewed(db_session, "I'm beat.", 5, 30, datetime(2026, 10, 10, 3))

    card = client.get("/api/study/board").json()["columns"]["remembered"][0]

    assert card["entry_id"] == entry_id
    assert card["type"] == "phrase"
    assert card["english_text"] == "I'm beat."
    assert card["retention"] == pytest.approx(1 / (1 + 10 / 270), abs=0.001)
    assert card["expression_count"] == 2


def test_never_studied_cards_have_no_recall(client: TestClient) -> None:
    _entry(client, "おすすめ", "recommendation", kind="word")

    card = client.get("/api/study/board").json()["columns"]["not_yet"][0]

    assert card["retention"] is None
    assert card["english_text"] == "recommendation"


def test_board_can_be_limited_to_a_kind_and_a_tag(client: TestClient) -> None:
    work = client.post("/api/tags", json={"name": "仕事"}).json()["id"]
    _entry(client, "おすすめ", "recommendation", kind="word")
    _entry(client, "疲れた", "I'm tired.")
    body = {
        "type": "word",
        "japanese_text": "残業",
        "tag_ids": [work],
        "expressions": [{"english_text": "overtime", "formality": "neutral", "source": "ai"}],
    }
    client.post("/api/entries", json=body)

    assert _columns(client, type="word")["not_yet"] == ["おすすめ", "残業"]
    assert _columns(client, tag_id=work)["not_yet"] == ["残業"]
    assert client.get("/api/study/board", params={"tag_id": 999}).status_code == 404
