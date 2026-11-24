from collections.abc import Generator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.settings import get_key_checker
from app.core.config import Settings, settings
from app.main import app
from app.services.llm.anthropic_llm import AnthropicLlm
from app.services.llm.factory import ConfiguredLlmFactory
from app.services.llm.mock_llm import MockLlm


@pytest.fixture(autouse=True)
def no_env_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr(settings, "gemini_api_key", "")


def _keys(client: TestClient) -> dict[str, Any]:
    return {k["provider"]: k for k in client.get("/api/settings").json()["api_keys"]}


def test_no_keys_are_set_at_first(client: TestClient) -> None:
    keys = _keys(client)

    assert keys["anthropic"] == {
        "provider": "anthropic",
        "label": "Anthropic（Claude）",
        "source": None,
        "last4": None,
        "masked": None,
    }
    assert keys["gemini"]["source"] is None


def test_a_key_from_env_is_shown_as_such(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "anthropic_api_key", "sk-ant-env-key-WXYZ")

    assert _keys(client)["anthropic"]["source"] == "env"
    assert _keys(client)["anthropic"]["last4"] == "WXYZ"


def test_a_key_entered_in_the_app_is_kept_but_never_sent_back(client: TestClient) -> None:
    response = client.patch("/api/settings", json={"anthropic_api_key": "  sk-ant-secret-ABCD  "})

    assert response.status_code == 200
    assert "sk-ant-secret" not in response.text
    assert _keys(client)["anthropic"] == {
        "provider": "anthropic",
        "label": "Anthropic（Claude）",
        "source": "app",
        "last4": "ABCD",
        "masked": "sk-ant-••••••••ABCD",
    }
    assert "sk-ant-secret" not in client.get("/api/settings").text


def test_a_key_can_be_removed(client: TestClient) -> None:
    client.patch("/api/settings", json={"gemini_api_key": "AIza-gemini-1234"})

    client.patch("/api/settings", json={"gemini_api_key": None})

    assert _keys(client)["gemini"]["source"] is None


def test_each_model_says_which_key_it_needs(client: TestClient) -> None:
    models = {m["id"]: m for m in client.get("/api/settings").json()["available_models"]}

    assert models["claude-haiku-5-5"]["provider"] == "anthropic"
    assert models["gemini-3.8-flash"]["provider"] == "gemini"


def test_the_ai_uses_the_app_key_before_env() -> None:
    config = Settings(_env_file=None, anthropic_api_key="", app_env="development")  # type: ignore[call-arg]

    with_key = ConfiguredLlmFactory(config, keys={"anthropic": "sk-app"})
    without = ConfiguredLlmFactory(config, keys={"anthropic": None})

    assert isinstance(with_key.for_model("claude-haiku-5-5"), AnthropicLlm)
    assert isinstance(without.for_model("claude-haiku-5-5"), MockLlm)


class FakeChecker:
    def __init__(self, error: str | None = None) -> None:
        self.error = error
        self.checked: list[tuple[str, str]] = []

    def __call__(self, provider: str, key: str) -> str | None:
        self.checked.append((provider, key))
        return self.error


@pytest.fixture
def checker() -> Generator[FakeChecker, None, None]:
    fake = FakeChecker()
    app.dependency_overrides[get_key_checker] = lambda: fake
    yield fake


def test_a_key_can_be_checked(client: TestClient, checker: FakeChecker) -> None:
    client.patch("/api/settings", json={"anthropic_api_key": "sk-ant-good"})

    response = client.post("/api/settings/api-keys/anthropic/check")

    assert response.json() == {"ok": True, "message": "接続できました"}
    assert checker.checked == [("anthropic", "sk-ant-good")]


def test_a_bad_key_says_why(client: TestClient, checker: FakeChecker) -> None:
    checker.error = "キーが正しくありません"
    client.patch("/api/settings", json={"anthropic_api_key": "sk-ant-bad"})

    body = client.post("/api/settings/api-keys/anthropic/check").json()

    assert body == {"ok": False, "message": "キーが正しくありません"}


def test_checking_without_a_key(client: TestClient, checker: FakeChecker) -> None:
    body = client.post("/api/settings/api-keys/gemini/check").json()

    assert body == {"ok": False, "message": "キーが設定されていません"}
    assert checker.checked == []


def test_a_short_key_shows_only_its_end(client: TestClient) -> None:
    client.patch("/api/settings", json={"gemini_api_key": "short-1234"})

    assert _keys(client)["gemini"]["masked"] == "••••••••1234"
