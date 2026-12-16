"""One AI explanation per word, made on first request and kept."""

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.ai import get_llm_factory
from app.main import app
from app.models import VocabItem
from app.services.ai_service import WordFacts, explain_word
from app.services.llm.mock_llm import MockLlm
from tests.fakes import FakeAnthropic, FixedLlmFactory, claude, tool_use_response
from tests.study_helpers import save, vocab

EXPLANATION: dict[str, Any] = {
    "point": "tired より強い「くたくた」",
    "usage": "be動詞の後で補語。I'm exhausted. のように使う",
    "look_alikes": [{"word": "exhaustive", "note": "「徹底的な」。疲れの意味はない"}],
    "related": [{"expression": "worn out", "note": "口語でほぼ同じ"}],
}

FACTS = WordFacts(
    headword="exhausted",
    meanings=["形容詞: 疲れ切った"],
    cefr="B1",
    example="I'm exhausted after that long meeting.",
    look_alikes=["exhaustive", "exhaust"],
)


def test_explain_word_sends_the_word_its_example_and_look_alikes() -> None:
    fake = FakeAnthropic(tool_use_response(EXPLANATION, name="explain_word"))

    result = explain_word(claude(fake), FACTS, model="claude-haiku-4-5")

    [call] = fake.calls
    assert call["tools"][0]["name"] == "explain_word"
    sent = call["messages"][0]["content"]
    for part in ("exhausted", "形容詞: 疲れ切った", "after that long meeting", "exhaustive"):
        assert part in sent
    assert result.look_alikes[0].word == "exhaustive"


def test_the_mock_explains_without_an_api_key() -> None:
    assert "【モック】" in explain_word(MockLlm(), FACTS, model="mock").point


@pytest.fixture
def fake() -> FakeAnthropic:
    fake = FakeAnthropic(tool_use_response(EXPLANATION, name="explain_word"))
    app.dependency_overrides[get_llm_factory] = lambda: FixedLlmFactory(claude(fake))
    return fake


def _exhausted(client: TestClient, db_session: Session) -> VocabItem:
    save(client, "疲れた", "I'm exhausted.", vocab("exhausted", "疲れ切った", "B1"))
    return db_session.query(VocabItem).filter_by(headword="exhausted").one()


def test_a_word_is_explained_once_and_then_from_the_saved_copy(
    client: TestClient, db_session: Session, fake: FakeAnthropic
) -> None:
    item = _exhausted(client, db_session)
    item.confusables = json.dumps([{"word": "exhaustive", "meaning_ja": "徹底的な"}])
    db_session.commit()

    first = client.post(f"/api/vocab/{item.id}/explanation").json()
    again = client.post(f"/api/vocab/{item.id}/explanation").json()

    assert first == {**EXPLANATION, "cached": False}
    assert again == {**EXPLANATION, "cached": True}
    assert len(fake.calls) == 1
    sent = fake.calls[0]["messages"][0]["content"]
    assert "I'm exhausted." in sent and "exhaustive" in sent


def test_a_missing_word_is_not_found(client: TestClient, fake: FakeAnthropic) -> None:
    assert client.post("/api/vocab/999/explanation").status_code == 404
    assert fake.calls == []


# Explanations written elsewhere (Claude Desktop through the MCP server) and saved here,
# so the word book does not pay for the AI.


def test_words_waiting_for_an_explanation_come_with_what_is_known_about_them(
    client: TestClient, db_session: Session
) -> None:
    item = _exhausted(client, db_session)
    item.confusables = json.dumps([{"word": "exhaustive", "meaning_ja": "徹底的な"}])
    db_session.commit()

    pending = client.get("/api/vocab/explanations/pending", params={"limit": 10}).json()

    [word] = [w for w in pending["words"] if w["headword"] == "exhausted"]
    assert word == {
        "id": item.id,
        "headword": "exhausted",
        "kind": "word",
        "cefr": "B1",
        "meanings": ["形容詞: 疲れ切った"],
        "example": "I'm exhausted.",
        "look_alikes": ["exhaustive"],
    }
    assert pending["remaining"] == len(pending["words"])


def test_pending_words_come_in_batches(client: TestClient, db_session: Session) -> None:
    save(
        client,
        "疲れた",
        "I'm exhausted.",
        vocab("exhausted", "疲れ切った"),
        vocab("sleepy", "眠い"),
    )

    pending = client.get("/api/vocab/explanations/pending", params={"limit": 1}).json()

    assert len(pending["words"]) == 1
    assert pending["remaining"] >= 2


def test_a_saved_explanation_is_used_without_the_ai(
    client: TestClient, db_session: Session, fake: FakeAnthropic
) -> None:
    item = _exhausted(client, db_session)

    saved = client.put(f"/api/vocab/{item.id}/explanation", json=EXPLANATION)
    shown = client.post(f"/api/vocab/{item.id}/explanation").json()
    pending = client.get("/api/vocab/explanations/pending").json()

    assert saved.status_code == 200
    assert shown == {**EXPLANATION, "cached": True}
    assert fake.calls == []
    assert "exhausted" not in [w["headword"] for w in pending["words"]]


def test_an_explanation_needs_its_point(client: TestClient, db_session: Session) -> None:
    item = _exhausted(client, db_session)

    response = client.put(f"/api/vocab/{item.id}/explanation", json={**EXPLANATION, "point": ""})

    assert response.status_code == 422
    assert client.put("/api/vocab/999/explanation", json=EXPLANATION).status_code == 404


def test_the_word_page_shows_the_saved_explanation_without_asking_the_ai(
    client: TestClient, db_session: Session, fake: FakeAnthropic
) -> None:
    item = _exhausted(client, db_session)
    assert client.get(f"/api/vocab/{item.id}").json()["explanation"] is None

    client.put(f"/api/vocab/{item.id}/explanation", json=EXPLANATION)

    assert client.get(f"/api/vocab/{item.id}").json()["explanation"] == EXPLANATION
    assert fake.calls == []
