from typing import Any

import anthropic
import httpx2
import pytest

from app.services.llm.base import AiProviderError, ChatRequest, ChatTool, ChatTurn
from app.services.llm.mock_llm import MockLlm
from tests.fakes import FakeAnthropic, claude, text_response, tool_use_response

TOOL = ChatTool(
    name="propose_words",
    description="Show word cards",
    schema={
        "type": "object",
        "properties": {"words": {"type": "array", "items": {"type": "string"}}},
        "required": ["words"],
        "additionalProperties": False,
    },
)


def _request(*turns: ChatTurn) -> ChatRequest:
    return ChatRequest(
        system="You are a tutor.",
        history=list(turns) or [ChatTurn("user", "hi")],
        tool=TOOL,
        model="claude-haiku-5-5",
    )


def test_sends_the_whole_history_and_returns_the_reply() -> None:
    fake = FakeAnthropic(text_response("Sure!"))

    reply = claude(fake).chat(
        _request(
            ChatTurn("user", "あいつって誰？"),
            ChatTurn("assistant", "誰のこと？"),
            ChatTurn("user", "上司"),
        )
    )

    [call] = fake.calls
    assert call["messages"] == [
        {"role": "user", "content": "あいつって誰？"},
        {"role": "assistant", "content": "誰のこと？"},
        {"role": "user", "content": "上司"},
    ]
    assert call["system"] == "You are a tutor."
    [tool] = call["tools"]
    assert tool["name"] == "propose_words"
    assert tool["strict"] is True
    assert reply.text == "Sure!"
    assert reply.tool_inputs == []
    assert reply.usage.input_tokens == 50


def test_a_tool_call_is_answered_and_the_reply_continues() -> None:
    first = tool_use_response({"words": ["freak out"]}, name="propose_words")
    fake = FakeAnthropic(first, text_response("登録候補を出しました。"))

    reply = claude(fake).chat(_request())

    assert len(fake.calls) == 2
    follow_up = fake.calls[1]["messages"]
    assert follow_up[-2] == {"role": "assistant", "content": first.content}
    [result] = follow_up[-1]["content"]
    assert result["type"] == "tool_result"
    assert result["tool_use_id"] == "toolu_1"
    assert reply.tool_inputs == [{"words": ["freak out"]}]
    assert reply.text == "Here you go.\n\n登録候補を出しました。"
    assert reply.usage.input_tokens == 180 + 50


def test_stops_calling_after_a_few_tool_rounds() -> None:
    fake = FakeAnthropic(tool_use_response({"words": ["a"]}, name="propose_words"))

    reply = claude(fake).chat(_request())

    assert len(fake.calls) == 3
    assert len(reply.tool_inputs) == 3


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (text_response("", stop_reason="refusal"), "控えました"),
        (
            anthropic.APIConnectionError(request=httpx2.Request("POST", "https://x")),
            "失敗しました",
        ),
    ],
)
def test_failures_raise_provider_error(response: Any, message: str) -> None:
    with pytest.raises(AiProviderError, match=message):
        claude(FakeAnthropic(response)).chat(_request())


def test_mock_chats_without_a_key_and_proposes_a_word_when_asked_to_register() -> None:
    plain = MockLlm().chat(_request(ChatTurn("user", "こんにちは")))
    asked = MockLlm().chat(_request(ChatTurn("user", "freak out を登録して")))

    assert plain.text
    assert plain.tool_inputs == []
    assert asked.tool_inputs


def test_gemini_says_it_cannot_chat_yet() -> None:
    from typing import cast

    from google import genai

    from app.services.llm.gemini_llm import GeminiLlm

    with pytest.raises(AiProviderError, match="会話に対応していません"):
        GeminiLlm(cast(genai.Client, object())).chat(_request())
