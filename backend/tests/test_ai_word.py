from collections.abc import Generator
from typing import Any, cast

import anthropic
import pytest
from fastapi.testclient import TestClient

from app.api.ai import get_anthropic_client
from app.main import app
from app.services.ai_service import AiProviderError, describe_word
from tests.fakes import FakeAnthropic, tool_use_response

RESERVATION: dict[str, Any] = {
    "headword": "reservation",
    "kind": "word",
    "cefr": "B1",
    "japanese_text": "予約",
    "meanings": [
        {"part_of_speech": "noun", "meaning_ja": "予約"},
        {"part_of_speech": "noun", "meaning_ja": "ためらい・懸念"},
    ],
    "explanation": "ホテルやレストランの予約。bookingとほぼ同じ",
    "examples": [
        {
            "english_sentence": "I made a reservation for two.",
            "japanese_translation": "2名で予約しました",
        }
    ],
    "vocabulary": [
        {
            "surface": "made",
            "headword": "make",
            "kind": "word",
            "part_of_speech": "verb",
            "meaning_ja": "する",
            "cefr": "A1",
        }
    ],
}


def _describe(fake: FakeAnthropic, text: str = "予約") -> Any:
    return describe_word(cast(anthropic.Anthropic, fake), text, model="claude-haiku-4-5")


def test_describe_word_asks_with_a_strict_tool_and_parses_it() -> None:
    fake = FakeAnthropic(tool_use_response(RESERVATION, name="describe_word"))

    result = _describe(fake)

    [call] = fake.calls
    [tool] = call["tools"]
    assert tool["name"] == "describe_word"
    assert tool["strict"] is True
    assert set(tool["input_schema"]["required"]) == {
        "headword",
        "kind",
        "cefr",
        "japanese_text",
        "meanings",
        "explanation",
        "examples",
        "vocabulary",
    }
    assert "予約" in str(call["messages"])
    assert result.headword == "reservation"
    assert [m.meaning_ja for m in result.meanings] == ["予約", "ためらい・懸念"]
    assert result.examples[0].english_sentence == "I made a reservation for two."
    assert result.model == "claude-haiku-4-5"


@pytest.mark.parametrize(
    "response",
    [
        tool_use_response({**RESERVATION, "meanings": []}, name="describe_word"),
        tool_use_response({"headword": "x"}, name="describe_word"),
        tool_use_response(RESERVATION, name="other_tool"),
    ],
    ids=["no-meaning", "invalid-shape", "no-matching-tool-call"],
)
def test_unusable_word_description_is_a_provider_error(response: Any) -> None:
    with pytest.raises(AiProviderError):
        _describe(FakeAnthropic(response))


@pytest.fixture
def fake_word_ai(client: TestClient) -> Generator[FakeAnthropic, None, None]:
    fake = FakeAnthropic(tool_use_response(RESERVATION, name="describe_word"))
    app.dependency_overrides[get_anthropic_client] = lambda: fake
    yield fake


def test_word_lookup_previews_without_saving(
    client: TestClient, fake_word_ai: FakeAnthropic
) -> None:
    response = client.post("/api/ai/word", json={"text": "予約"})

    assert response.status_code == 200
    body = response.json()
    assert body["headword"] == "reservation"
    assert body["cefr"] == "B1"
    assert body["vocab_id"] is None
    assert client.get("/api/vocab").json()["total"] == 0
    assert client.get("/api/entries").json()["total"] == 0


def test_word_lookup_points_at_the_word_if_already_registered(
    client: TestClient, fake_word_ai: FakeAnthropic
) -> None:
    client.post(
        "/api/entries",
        json={
            "type": "phrase",
            "japanese_text": "予約した",
            "expressions": [
                {"english_text": "Reservation made.", "formality": "neutral", "source": "ai"}
            ],
        },
    )
    [known] = client.get("/api/vocab", params={"query": "reservation"}).json()["items"]

    body = client.post("/api/ai/word", json={"text": "reservation"}).json()

    assert body["vocab_id"] == known["id"]


def test_word_lookup_rejects_blank_text(client: TestClient, fake_word_ai: FakeAnthropic) -> None:
    assert client.post("/api/ai/word", json={"text": " "}).status_code == 422
    assert fake_word_ai.calls == []
