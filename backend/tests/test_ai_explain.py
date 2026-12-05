from typing import Any

import pytest

from app.services.ai_service import AiProviderError, QuizQuestion, explain_answer
from app.services.llm.mock_llm import MockLlm
from tests.fakes import FakeAnthropic, claude, tool_use_response

EXPLANATION: dict[str, Any] = {
    "point": "空欄は名詞 decision を修飾するので形容詞 final が入る",
    "grammar": "the ___ decision: 冠詞と名詞の間は形容詞の位置",
    "why_not": [{"choice": "finally", "reason": "副詞「ついに」。名詞は修飾できない"}],
    "word_notes": "final は「最後の・最終的な」。final exam, final answer などの形でよく使う",
    "related": [{"expression": "last", "note": "順番で最後。final は決定的な最後"}],
}

QUESTION = QuizQuestion(
    quiz_type="cloze",
    prompt="That's the _____ decision.",
    hint="それが最終決定だ。",
    choices=["final", "finally", "finish", "fine"],
    answer="final",
    selected="finally",
    correct=False,
    headword="final",
    meanings=["形容詞: 最後の・最終的な"],
    cefr="A2",
)


def test_explain_answer_sends_the_whole_question_and_parses_the_explanation() -> None:
    fake = FakeAnthropic(tool_use_response(EXPLANATION, name="explain_answer"))

    result = explain_answer(claude(fake), QUESTION, model="claude-haiku-4-5")

    [call] = fake.calls
    [tool] = call["tools"]
    assert tool["name"] == "explain_answer"
    assert set(tool["input_schema"]["required"]) == set(EXPLANATION)
    sent = call["messages"][0]["content"]
    for part in ("That's the _____ decision.", "それが最終決定だ。", "finish", "正解: final"):
        assert part in sent
    assert "学習者の答え: finally（不正解）" in sent
    assert result.point == EXPLANATION["point"]
    assert result.why_not[0].choice == "finally"
    assert result.related[0].expression == "last"


def test_a_right_answer_is_sent_as_right() -> None:
    fake = FakeAnthropic(tool_use_response(EXPLANATION, name="explain_answer"))
    right = QuizQuestion(**{**QUESTION.__dict__, "selected": "final", "correct": True})

    explain_answer(claude(fake), right, model="claude-haiku-4-5")

    assert "学習者の答え: final（正解）" in fake.calls[0]["messages"][0]["content"]


def test_a_malformed_explanation_is_a_provider_error() -> None:
    fake = FakeAnthropic(tool_use_response({"point": "x"}, name="explain_answer"))

    with pytest.raises(AiProviderError):
        explain_answer(claude(fake), QUESTION, model="claude-haiku-4-5")


def test_the_mock_explains_without_an_api_key() -> None:
    result = explain_answer(MockLlm(), QUESTION, model="mock")

    assert "【モック】" in result.point
    assert result.why_not[0].choice == "finally"
