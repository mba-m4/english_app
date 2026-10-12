from collections.abc import Generator
from datetime import date, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.clock import get_today
from app.main import app
from app.models import Entry

TODAY = date(2026, 10, 12)


@pytest.fixture(autouse=True)
def fixed_today() -> Generator[None, None, None]:
    app.dependency_overrides[get_today] = lambda: TODAY
    yield
    app.dependency_overrides.pop(get_today, None)


def _create(
    client: TestClient, db: Session, japanese_text: str, created_at: datetime, type_: str = "phrase"
) -> int:
    body = {
        "type": type_,
        "japanese_text": japanese_text,
        "expressions": [{"english_text": "x", "formality": "casual", "source": "manual"}],
    }
    entry_id: int = client.post("/api/entries", json=body).json()["id"]
    entry = db.get(Entry, entry_id)
    assert entry is not None
    entry.created_at = created_at  # naive UTC, as stored
    db.commit()
    return entry_id


def _texts(client: TestClient, **params: Any) -> list[str]:
    response = client.get("/api/entries", params=params)
    assert response.status_code == 200, response.json()
    return [item["japanese_text"] for item in response.json()["items"]]


@pytest.fixture
def seeded(client: TestClient, db_session: Session) -> None:
    # Asia/Tokyo is UTC+9, so "today" (10/12 JST) starts at 10/11 15:00 UTC.
    _create(client, db_session, "先月", datetime(2026, 9, 1, 3, 0))
    _create(client, db_session, "6日前", datetime(2026, 10, 6, 1, 0), type_="word")
    _create(client, db_session, "昨日の夜", datetime(2026, 10, 11, 14, 59))
    _create(client, db_session, "今日の朝", datetime(2026, 10, 11, 15, 0), type_="word")


def test_list_items_include_created_at(client: TestClient, seeded: None) -> None:
    item = client.get("/api/entries").json()["items"][0]

    assert item["created_at"] == "2026-10-11T15:00:00Z"


def test_list_sorts_newest_first_by_default_and_oldest_on_request(
    client: TestClient, seeded: None
) -> None:
    assert _texts(client) == ["今日の朝", "昨日の夜", "6日前", "先月"]
    assert _texts(client, sort="oldest") == ["先月", "6日前", "昨日の夜", "今日の朝"]


def test_list_sorts_by_created_at_not_id(client: TestClient, db_session: Session) -> None:
    _create(client, db_session, "先に登録・新しい日付", datetime(2026, 10, 1))
    _create(client, db_session, "後に登録・古い日付", datetime(2026, 9, 1))

    assert _texts(client) == ["先に登録・新しい日付", "後に登録・古い日付"]


def test_list_filters_by_local_added_date(client: TestClient, seeded: None) -> None:
    assert _texts(client, added="today") == ["今日の朝"]
    assert _texts(client, added="week") == ["今日の朝", "昨日の夜", "6日前"]


def test_list_filters_by_type(client: TestClient, seeded: None) -> None:
    assert _texts(client, type="word") == ["今日の朝", "6日前"]
    assert _texts(client, type="phrase", added="week") == ["昨日の夜"]


def test_list_rejects_unknown_sort_or_added(client: TestClient) -> None:
    for params in ({"sort": "random"}, {"added": "month"}, {"type": "sentence"}):
        assert client.get("/api/entries", params=params).status_code == 422, params
