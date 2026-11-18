from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from app.api.ai import get_llm_factory
from app.main import app
from tests.fakes import (
    SUGGESTED_EXPRESSIONS,
    FakeAnthropic,
    FixedLlmFactory,
    claude,
    tool_use_response,
)


@pytest.fixture
def fake_ai(client: TestClient) -> Generator[FakeAnthropic, None, None]:
    fake = FakeAnthropic(tool_use_response({"expressions": SUGGESTED_EXPRESSIONS}))
    app.dependency_overrides[get_llm_factory] = lambda: FixedLlmFactory(claude(fake))
    yield fake


def test_suggest_returns_expressions_without_saving(
    client: TestClient, fake_ai: FakeAnthropic
) -> None:
    response = client.post("/api/ai/suggest", json={"text": "あいつマジむかつく"})

    assert response.status_code == 200
    body = response.json()
    assert body["expressions"] == SUGGESTED_EXPRESSIONS
    assert body["duplicate_candidates"] == []
    assert body["model"] == "claude-haiku-5-5"
    assert body["usage"] == {"input_tokens": 180, "output_tokens": 240}
    assert client.get("/api/entries").json()["total"] == 0


def test_suggest_rejects_blank_text(client: TestClient, fake_ai: FakeAnthropic) -> None:
    response = client.post("/api/ai/suggest", json={"text": "  "})

    assert response.status_code == 422
    assert fake_ai.calls == []


def test_suggest_without_api_key_returns_provider_error(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.core.config.settings.anthropic_api_key", "")
    # Development answers from the mock instead (test_mock_ai).
    monkeypatch.setattr("app.core.config.settings.app_env", "production")

    response = client.post("/api/ai/suggest", json={"text": "疲れた"})

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "AI_PROVIDER_ERROR"


def test_suggest_uses_the_model_chosen_in_settings(
    client: TestClient, fake_ai: FakeAnthropic
) -> None:
    client.patch("/api/settings", json={"ai_model": "claude-sonnet-5-5"})

    body = client.post("/api/ai/suggest", json={"text": "疲れた"}).json()

    assert fake_ai.calls[0]["model"] == "claude-sonnet-5-5"
    assert body["model"] == "claude-sonnet-5-5"


def test_suggest_returns_the_ids_of_the_scene_tags_the_ai_chose(client: TestClient) -> None:
    daily = client.post("/api/tags", json={"name": "日常"}).json()
    client.post("/api/tags", json={"name": "旅行"})
    fake = FakeAnthropic(
        tool_use_response({"expressions": SUGGESTED_EXPRESSIONS, "scene_tags": ["日常"]})
    )
    app.dependency_overrides[get_llm_factory] = lambda: FixedLlmFactory(claude(fake))

    body = client.post("/api/ai/suggest", json={"text": "疲れた"}).json()

    [tool] = fake.calls[0]["tools"]
    assert tool["input_schema"]["properties"]["scene_tags"]["items"]["enum"] == ["日常", "旅行"]
    assert body["suggested_tag_ids"] == [daily["id"]]


def test_japanese_input_is_kept_as_the_japanese_text(
    client: TestClient, fake_ai: FakeAnthropic
) -> None:
    body = client.post("/api/ai/suggest", json={"text": " 疲れた "}).json()

    assert body["japanese_text"] == "疲れた"
    assert "疲れた" in str(fake_ai.calls[0]["messages"])


def test_english_input_gets_a_japanese_translation_from_the_ai(client: TestClient) -> None:
    fake = FakeAnthropic(
        tool_use_response({"japanese_text": "疲れ切った", "expressions": SUGGESTED_EXPRESSIONS})
    )
    app.dependency_overrides[get_llm_factory] = lambda: FixedLlmFactory(claude(fake))

    body = client.post("/api/ai/suggest", json={"text": "I'm exhausted."}).json()

    assert body["japanese_text"] == "疲れ切った"
    assert "I'm exhausted." in str(fake.calls[0]["messages"])
    [tool] = fake.calls[0]["tools"]
    assert "japanese_text" in tool["input_schema"]["required"]


def test_english_input_without_a_translation_is_a_provider_error(
    client: TestClient, fake_ai: FakeAnthropic
) -> None:
    response = client.post("/api/ai/suggest", json={"text": "I'm exhausted."})

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "AI_PROVIDER_ERROR"


def test_english_chosen_by_hand_wins_over_kanji_in_the_text(client: TestClient) -> None:
    fake = FakeAnthropic(
        tool_use_response({"japanese_text": "渋谷に行った", "expressions": SUGGESTED_EXPRESSIONS})
    )
    app.dependency_overrides[get_llm_factory] = lambda: FixedLlmFactory(claude(fake))

    body = client.post(
        "/api/ai/suggest", json={"text": "I went to 渋谷.", "source_lang": "en"}
    ).json()

    assert body["japanese_text"] == "渋谷に行った"
    assert "英語" in fake.calls[0]["system"]


def test_japanese_chosen_by_hand_keeps_romaji_as_the_japanese_text(
    client: TestClient, fake_ai: FakeAnthropic
) -> None:
    body = client.post("/api/ai/suggest", json={"text": "tsukareta", "source_lang": "ja"}).json()

    assert body["japanese_text"] == "tsukareta"
    assert "日本語" in fake_ai.calls[0]["system"]


def test_unknown_source_language_is_rejected(client: TestClient, fake_ai: FakeAnthropic) -> None:
    response = client.post("/api/ai/suggest", json={"text": "hi", "source_lang": "fr"})

    assert response.status_code == 422
    assert fake_ai.calls == []
