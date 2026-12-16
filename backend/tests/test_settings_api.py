import re
import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient


def test_get_settings_returns_defaults_and_model_choices(client: TestClient) -> None:
    response = client.get("/api/settings")

    assert response.status_code == 200
    body = response.json()
    assert body["ai_model"] == "claude-haiku-5-5"
    assert body["daily_goal"] == 20
    assert [m["id"] for m in body["available_models"]] == [
        "claude-haiku-5-5",
        "claude-sonnet-5-5",
        "gemini-3.1-flash-lite",
        "gemini-3.8-flash",
        "claude-haiku-4-5",
    ]
    assert all(m["label"] for m in body["available_models"])


def test_a_gemini_model_can_be_chosen(client: TestClient) -> None:
    response = client.patch("/api/settings", json={"ai_model": "gemini-3.1-flash-lite"})

    assert response.status_code == 200
    assert client.get("/api/settings").json()["ai_model"] == "gemini-3.1-flash-lite"


def test_patch_settings_persists_partial_updates(client: TestClient) -> None:
    response = client.patch("/api/settings", json={"daily_goal": 30})

    assert response.status_code == 200
    assert response.json()["daily_goal"] == 30
    assert response.json()["ai_model"] == "claude-haiku-5-5"

    client.patch("/api/settings", json={"ai_model": "claude-sonnet-5-5"})

    body = client.get("/api/settings").json()
    assert body["ai_model"] == "claude-sonnet-5-5"
    assert body["daily_goal"] == 30


def test_patch_settings_rejects_unknown_model_and_bad_goal(client: TestClient) -> None:
    for payload in (
        {"ai_model": "gpt-4"},
        {"daily_goal": 0},
        {"daily_goal": 1001},
        {"daily_goal": None},
    ):
        response = client.patch("/api/settings", json=payload)
        assert response.status_code == 422, payload


def test_backup_downloads_a_sqlite_copy_of_the_database(client: TestClient, tmp_path: Path) -> None:
    client.post(
        "/api/entries",
        json={
            "type": "phrase",
            "japanese_text": "疲れた",
            "expressions": [{"english_text": "I'm tired.", "formality": "casual", "source": "ai"}],
        },
    )

    response = client.get("/api/settings/backup")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/vnd.sqlite3"
    assert re.fullmatch(
        r'attachment; filename="english_app-\d{8}-\d{6}\.db"',
        response.headers["content-disposition"],
    )
    backup = tmp_path / "backup.db"
    backup.write_bytes(response.content)
    with closing(sqlite3.connect(backup)) as conn:
        rows = conn.execute("SELECT japanese_text FROM entries").fetchall()
    assert rows == [("疲れた",)]


def test_time_limit_defaults_to_unlimited_and_takes_any_second_up_to_a_minute(
    client: TestClient,
) -> None:
    assert client.get("/api/settings").json()["time_limit_seconds"] is None

    for seconds in (1, 4, 13, 60, None):
        response = client.patch("/api/settings", json={"time_limit_seconds": seconds})
        assert response.status_code == 200, seconds
        assert response.json()["time_limit_seconds"] == seconds

    assert client.get("/api/settings").json()["time_limit_seconds"] is None


def test_time_limit_rejects_other_values(client: TestClient) -> None:
    for seconds in (0, -5, 61):
        response = client.patch("/api/settings", json={"time_limit_seconds": seconds})
        assert response.status_code == 422, seconds


def test_questions_per_session_default_to_20_and_take_any_count_up_to_100(
    client: TestClient,
) -> None:
    assert client.get("/api/settings").json()["session_size"] == 20
    assert client.get("/api/study/overview").json()["session_size"] == 20

    assert client.patch("/api/settings", json={"session_size": 30}).json()["session_size"] == 30
    assert client.get("/api/study/overview").json()["session_size"] == 30
    assert client.patch("/api/settings", json={"session_size": 15}).json()["session_size"] == 15
    for bad in (0, 101, None):
        assert client.patch("/api/settings", json={"session_size": bad}).status_code == 422


def test_ai_explanations_come_after_misses_unless_set_otherwise(client: TestClient) -> None:
    assert client.get("/api/settings").json()["auto_explanation"] == "missed"
    assert client.get("/api/study/overview").json()["auto_explanation"] == "missed"

    for mode in ("always", "never", "missed"):
        changed = client.patch("/api/settings", json={"auto_explanation": mode})
        assert changed.json()["auto_explanation"] == mode
        assert client.get("/api/study/overview").json()["auto_explanation"] == mode
    for bad in ("sometimes", None):
        response = client.patch("/api/settings", json={"auto_explanation": bad})
        assert response.status_code == 422
