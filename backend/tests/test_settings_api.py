from fastapi.testclient import TestClient


def test_get_settings_returns_defaults_and_model_choices(client: TestClient) -> None:
    response = client.get("/api/settings")

    assert response.status_code == 200
    body = response.json()
    assert body["ai_model"] == "claude-haiku-4-5"
    assert body["daily_goal"] == 20
    assert [m["id"] for m in body["available_models"]] == [
        "claude-haiku-4-5",
        "claude-sonnet-5-5",
    ]
    assert all(m["label"] for m in body["available_models"])


def test_patch_settings_persists_partial_updates(client: TestClient) -> None:
    response = client.patch("/api/settings", json={"daily_goal": 30})

    assert response.status_code == 200
    assert response.json()["daily_goal"] == 30
    assert response.json()["ai_model"] == "claude-haiku-4-5"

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
