from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from app.api.ai import get_anthropic_client
from app.main import app
from tests.fakes import SUGGESTED_EXPRESSIONS, FakeAnthropic, tool_use_response


@pytest.fixture
def fake_ai(client: TestClient) -> Generator[FakeAnthropic, None, None]:
    fake = FakeAnthropic(tool_use_response({"expressions": SUGGESTED_EXPRESSIONS}))
    app.dependency_overrides[get_anthropic_client] = lambda: fake
    yield fake


def test_suggest_returns_expressions_without_saving(
    client: TestClient, fake_ai: FakeAnthropic
) -> None:
    response = client.post("/api/ai/suggest", json={"japanese_text": "あいつマジむかつく"})

    assert response.status_code == 200
    body = response.json()
    assert body["expressions"] == SUGGESTED_EXPRESSIONS
    assert body["duplicate_candidates"] == []
    assert body["model"] == "claude-haiku-4-5"
    assert body["usage"] == {"input_tokens": 180, "output_tokens": 240}
    assert client.get("/api/entries").json()["total"] == 0


def test_suggest_rejects_blank_text(client: TestClient, fake_ai: FakeAnthropic) -> None:
    response = client.post("/api/ai/suggest", json={"japanese_text": "  "})

    assert response.status_code == 422
    assert fake_ai.calls == []


def test_suggest_without_api_key_returns_provider_error(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.core.config.settings.anthropic_api_key", "")

    response = client.post("/api/ai/suggest", json={"japanese_text": "疲れた"})

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "AI_PROVIDER_ERROR"


def test_suggest_uses_the_model_chosen_in_settings(
    client: TestClient, fake_ai: FakeAnthropic
) -> None:
    client.patch("/api/settings", json={"ai_model": "claude-sonnet-5-5"})

    body = client.post("/api/ai/suggest", json={"japanese_text": "疲れた"}).json()

    assert fake_ai.calls[0]["model"] == "claude-sonnet-5-5"
    assert body["model"] == "claude-sonnet-5-5"


def test_suggest_returns_the_ids_of_the_scene_tags_the_ai_chose(client: TestClient) -> None:
    daily = client.post("/api/tags", json={"name": "日常"}).json()
    client.post("/api/tags", json={"name": "旅行"})
    fake = FakeAnthropic(
        tool_use_response({"expressions": SUGGESTED_EXPRESSIONS, "scene_tags": ["日常"]})
    )
    app.dependency_overrides[get_anthropic_client] = lambda: fake

    body = client.post("/api/ai/suggest", json={"japanese_text": "疲れた"}).json()

    [tool] = fake.calls[0]["tools"]
    assert tool["input_schema"]["properties"]["scene_tags"]["items"]["enum"] == ["日常", "旅行"]
    assert body["suggested_tag_ids"] == [daily["id"]]
