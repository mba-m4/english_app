from collections.abc import Generator
from typing import Any
from unittest.mock import ANY

import pytest
from fastapi.testclient import TestClient

from app.api.ai import get_llm_factory
from app.main import app
from tests.fakes import FakeAnthropic, FixedLlmFactory, claude, text_response, tool_use_response

FREAK_OUT: dict[str, Any] = {
    "kind": "idiom",
    "headword": "freak out",
    "part_of_speech": "句動詞",
    "meaning_ja": "パニックになる",
    "cefr": "B2",
    "example_sentence": "I totally freaked out.",
    "example_translation": "完全にパニクった。",
}


def _use_ai(*responses: Any) -> FakeAnthropic:
    fake = FakeAnthropic(*responses)
    app.dependency_overrides[get_llm_factory] = lambda: FixedLlmFactory(claude(fake))
    return fake


@pytest.fixture
def chat(client: TestClient) -> Generator[int, None, None]:
    yield client.post("/api/chat/conversations").json()["id"]


def _say(client: TestClient, conversation_id: int, text: str) -> Any:
    return client.post(
        f"/api/chat/conversations/{conversation_id}/messages", json={"content": text}
    )


def test_a_new_conversation_is_empty_and_listed(client: TestClient) -> None:
    created = client.post("/api/chat/conversations")

    assert created.status_code == 201
    conversation = created.json()
    assert conversation["title"] == "新しい会話"
    assert conversation["messages"] == []
    [listed] = client.get("/api/chat/conversations").json()
    assert listed["id"] == conversation["id"]


def test_sending_a_message_saves_it_with_the_ai_reply(client: TestClient, chat: int) -> None:
    fake = _use_ai(text_response("それはだるいね！英語だと I'm dreading work tomorrow."))

    response = _say(client, chat, "明日の仕事まじだるい")

    assert response.status_code == 200
    user, assistant = response.json()["messages"]
    assert (user["role"], user["content"]) == ("user", "明日の仕事まじだるい")
    assert assistant["role"] == "assistant"
    assert assistant["content"].startswith("それはだるいね")
    assert assistant["candidates"] == []
    [call] = fake.calls
    assert call["messages"] == [{"role": "user", "content": "明日の仕事まじだるい"}]
    assert call["tools"][0]["name"] == "propose_words"
    assert "聞き返" in call["system"]
    conversation = client.get(f"/api/chat/conversations/{chat}").json()
    assert conversation["title"] == "明日の仕事まじだるい"
    assert [m["role"] for m in conversation["messages"]] == ["user", "assistant"]


def test_the_whole_conversation_is_sent_each_time(client: TestClient, chat: int) -> None:
    fake = _use_ai(text_response("あいつって誰のこと？"), text_response("上司か、なるほど。"))

    _say(client, chat, "あいつマジむかつく")
    _say(client, chat, "上司のこと")

    assert fake.calls[1]["messages"] == [
        {"role": "user", "content": "あいつマジむかつく"},
        {"role": "assistant", "content": "あいつって誰のこと？"},
        {"role": "user", "content": "上司のこと"},
    ]


def test_words_the_ai_proposes_become_candidate_cards(client: TestClient, chat: int) -> None:
    _use_ai(
        tool_use_response({"words": [FREAK_OUT]}, name="propose_words"), text_response("どうぞ")
    )

    _, assistant = _say(client, chat, "freak out を登録して").json()["messages"]

    [card] = assistant["candidates"]
    assert card["headword"] == "freak out"
    assert card["meaning_ja"] == "パニックになる"
    assert card["example_sentence"] == "I totally freaked out."
    assert card["status"] == "pending"
    assert card["vocab_id"] is None


def test_proposed_words_are_mentioned_to_the_ai_later(client: TestClient, chat: int) -> None:
    fake = _use_ai(
        tool_use_response({"words": [FREAK_OUT]}, name="propose_words"),
        text_response("候補です"),
        text_response("ok"),
    )
    _say(client, chat, "freak out を登録して")
    _say(client, chat, "ありがとう")

    earlier_reply = fake.calls[2]["messages"][1]["content"]
    assert "freak out" in earlier_reply


def test_registering_a_card_adds_the_word_with_the_chat_sentence(
    client: TestClient, chat: int
) -> None:
    _use_ai(
        tool_use_response({"words": [FREAK_OUT]}, name="propose_words"), text_response("どうぞ")
    )
    _, assistant = _say(client, chat, "freak out を登録して").json()["messages"]
    card_id = assistant["candidates"][0]["id"]

    card = client.post(f"/api/chat/candidates/{card_id}/register").json()

    assert card["status"] == "registered"
    word = client.get(f"/api/vocab/{card['vocab_id']}").json()
    assert word["headword"] == "freak out"
    assert word["contexts"] == [
        {
            "id": ANY,
            "english_sentence": "I totally freaked out.",
            "japanese_translation": "完全にパニクった。",
            "source": "chat",
            "conversation_id": chat,
            "diary_id": None,
            "essay_id": None,
        }
    ]


def test_a_card_can_be_dismissed(client: TestClient, chat: int) -> None:
    _use_ai(
        tool_use_response({"words": [FREAK_OUT]}, name="propose_words"), text_response("どうぞ")
    )
    _, assistant = _say(client, chat, "freak out を登録して").json()["messages"]

    card = client.post(f"/api/chat/candidates/{assistant['candidates'][0]['id']}/dismiss").json()

    assert card["status"] == "dismissed"
    assert client.get("/api/vocab").json()["total"] == 0


def test_a_failed_ai_call_saves_nothing(client: TestClient, chat: int) -> None:
    _use_ai(text_response("", stop_reason="refusal"))

    response = _say(client, chat, "hello")

    assert response.status_code == 502
    assert client.get(f"/api/chat/conversations/{chat}").json()["messages"] == []


def test_deleting_a_conversation_keeps_registered_words(client: TestClient, chat: int) -> None:
    _use_ai(
        tool_use_response({"words": [FREAK_OUT]}, name="propose_words"), text_response("どうぞ")
    )
    _, assistant = _say(client, chat, "freak out を登録して").json()["messages"]
    card = client.post(f"/api/chat/candidates/{assistant['candidates'][0]['id']}/register").json()

    assert client.delete(f"/api/chat/conversations/{chat}").status_code == 204

    assert client.get("/api/chat/conversations").json() == []
    word = client.get(f"/api/vocab/{card['vocab_id']}").json()
    assert word["contexts"][0]["conversation_id"] is None


def test_an_unknown_conversation_is_404(client: TestClient) -> None:
    assert client.get("/api/chat/conversations/999").status_code == 404
