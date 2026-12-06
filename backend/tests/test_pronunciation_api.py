"""Pronunciation (IPA) for every word, filled in by the AI in batches."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.ai import get_llm_factory
from app.main import app
from app.services.ai_service import transcribe_words
from tests.fakes import FakeAnthropic, FixedLlmFactory, claude, tool_use_response
from tests.study_helpers import save, vocab


def _ipa(*pairs: tuple[str, str]) -> Any:
    return tool_use_response(
        {"words": [{"headword": h, "ipa": i} for h, i in pairs]}, name="transcribe_words"
    )


def test_transcribe_words_sends_the_headwords_and_reads_back_ipa() -> None:
    fake = FakeAnthropic(_ipa(("exhausted", "ɪɡˈzɔːstɪd"), ("give up", "ɡɪv ˈʌp")))

    result = transcribe_words(claude(fake), ["exhausted", "give up"], model="claude-haiku-4-5")

    assert result == {"exhausted": "ɪɡˈzɔːstɪd", "give up": "ɡɪv ˈʌp"}
    sent = fake.calls[0]["messages"][0]["content"]
    assert "exhausted" in sent and "give up" in sent


@pytest.fixture
def fake() -> FakeAnthropic:
    fake = FakeAnthropic(_ipa(("exhausted", "/ɪɡˈzɔːstɪd/"), ("other", "ʌðər")))
    app.dependency_overrides[get_llm_factory] = lambda: FixedLlmFactory(claude(fake))
    return fake


def _vocab_id(client: TestClient, headword: str) -> int:
    items = client.get("/api/vocab", params={"query": headword}).json()["items"]
    return int(next(i["id"] for i in items if i["headword"] == headword))


def test_missing_pronunciations_are_filled_once(client: TestClient, fake: FakeAnthropic) -> None:
    save(client, "疲れた", "I'm exhausted.", vocab("exhausted", "疲れ切った", "B1"))
    save(client, "眠い", "I'm sleepy.", vocab("sleepy", "眠い"))

    first = client.post("/api/vocab/pronunciations").json()
    again = client.post("/api/vocab/pronunciations").json()

    assert first == {"filled": 1, "remaining": 0}
    assert again == {"filled": 0, "remaining": 0}
    assert len(fake.calls) == 1
    detail = client.get(f"/api/vocab/{_vocab_id(client, 'exhausted')}").json()
    # Slashes are the page's to add.
    assert detail["ipa"] == "ɪɡˈzɔːstɪd"
    # The AI skipped "sleepy": kept empty so it is not asked again and again.
    assert client.get(f"/api/vocab/{_vocab_id(client, 'sleepy')}").json()["ipa"] is None


def test_a_quiz_item_carries_the_pronunciation(client: TestClient, fake: FakeAnthropic) -> None:
    save(client, "疲れた", "I'm exhausted.", vocab("exhausted", "疲れ切った", "B1"))
    client.post("/api/vocab/pronunciations")

    items = client.post("/api/study/session", json={"quiz_type": "en_to_ja"}).json()["items"]

    assert next(i for i in items if i["prompt"] == "exhausted")["ipa"] == "ɪɡˈzɔːstɪd"
