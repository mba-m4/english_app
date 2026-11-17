"""Without an API key in development, the AI endpoints answer from the sample word book."""

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def no_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.core.config.settings.anthropic_api_key", "")
    monkeypatch.setattr("app.core.config.settings.app_env", "development")


def test_suggest_answers_a_known_phrase_from_the_sample(client: TestClient) -> None:
    health = client.post("/api/tags", json={"name": "体調"}).json()["id"]

    response = client.post("/api/ai/suggest", json={"text": "疲れた"})

    assert response.status_code == 200
    body = response.json()
    assert body["japanese_text"] == "疲れた"
    assert body["expressions"][0]["english_text"] == "I'm exhausted."
    assert body["suggested_tag_ids"] == [health]
    vocabulary = body["expressions"][0]["vocabulary"]
    assert {"headword": "exhausted", "meaning_ja": "疲れ切った", "cefr": "B1"}.items() <= next(
        v for v in vocabulary if v["surface"] == "exhausted"
    ).items()


def test_suggest_answers_other_text_with_random_sample_phrases(client: TestClient) -> None:
    body = client.post("/api/ai/suggest", json={"text": "宇宙に行きたい"}).json()

    assert body["japanese_text"] == "宇宙に行きたい"
    assert len(body["expressions"]) == 3
    assert all("【モック】" in e["nuance"] for e in body["expressions"])
    assert all(e["vocabulary"] for e in body["expressions"])


def test_suggest_keeps_english_input_as_the_first_expression(client: TestClient) -> None:
    body = client.post("/api/ai/suggest", json={"text": "I want a passport."}).json()

    assert body["japanese_text"]
    first = body["expressions"][0]
    assert first["english_text"] == "I want a passport."
    assert {v["headword"] for v in first["vocabulary"]} >= {"I", "want", "a", "passport"}
    # Words the sample knows keep their meaning; others are marked as mock.
    want = next(v for v in first["vocabulary"] if v["headword"] == "want")
    passport = next(v for v in first["vocabulary"] if v["headword"] == "passport")
    assert "【モック】" not in want["meaning_ja"]
    assert "【モック】" in passport["meaning_ja"]


def test_word_known_to_the_sample_gets_its_meaning_and_phrases(client: TestClient) -> None:
    response = client.post("/api/ai/word", json={"text": "exhausted"})

    assert response.status_code == 200
    body = response.json()
    assert body["headword"] == "exhausted"
    assert body["cefr"] == "B1"
    assert body["meanings"][0]["meaning_ja"] == "疲れ切った"
    assert len(body["examples"]) == 3
    assert all("exhausted" in e["english_sentence"].lower() for e in body["examples"])


def test_unknown_word_gets_mock_meaning_and_example_sentences(client: TestClient) -> None:
    body = client.post("/api/ai/word", json={"text": "Passport"}).json()

    assert body["headword"] == "passport"
    assert "【モック】" in body["meanings"][0]["meaning_ja"]
    assert len(body["examples"]) == 3
    assert all("passport" in e["english_sentence"] for e in body["examples"])
    assert body["vocabulary"]


def test_unknown_word_is_not_given_a_second_meaning_by_its_examples(client: TestClient) -> None:
    # The examples contain the word itself; its meaning comes from `meanings` only, so
    # saving the lookup must not register a second 【モック】 meaning for it.
    body = client.post("/api/ai/word", json={"text": "serendipity"}).json()

    assert [v for v in body["vocabulary"] if v["headword"] == "serendipity"] == []


def test_japanese_word_is_looked_up_by_meaning(client: TestClient) -> None:
    body = client.post("/api/ai/word", json={"text": "会議"}).json()

    assert body["headword"] == "meeting"


def test_production_without_api_key_is_still_an_error(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.core.config.settings.app_env", "production")

    response = client.post("/api/ai/word", json={"text": "exhausted"})

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "AI_PROVIDER_ERROR"
