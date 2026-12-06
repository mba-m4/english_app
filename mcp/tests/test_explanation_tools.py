"""Claude Desktop writes word explanations and saves them, so the app pays no API fee."""

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from english_app_mcp.tools import ExplanationInput, list_unexplained_words, save_explanations
from tests.fake_backend import FakeBackend


@pytest.fixture
def backend() -> FakeBackend:
    return FakeBackend()


def _explanation(vocab_id: int, point: str = "tired より強い「くたくた」") -> ExplanationInput:
    return ExplanationInput.model_validate(
        {
            "vocab_id": vocab_id,
            "point": point,
            "usage": "be動詞の後で補語",
            "look_alikes": [{"word": "exhaustive", "note": "「徹底的な」"}],
            "related": [{"expression": "worn out", "note": "口語でほぼ同じ"}],
        }
    )


async def test_lists_the_words_to_explain_with_what_to_write_from(backend: FakeBackend) -> None:
    vocab_id = backend.add(
        "exhausted", "疲れ切った", part_of_speech="形容詞", cefr="B1", sentence="I'm exhausted."
    )
    backend.items[vocab_id]["look_alikes"] = ["exhaustive", "exhaust"]

    text = await list_unexplained_words(backend.api(), 10)

    assert "残り1語" in text
    assert f"id: {vocab_id}" in text
    for part in ("exhausted", "形容詞: 疲れ切った", "B1", "I'm exhausted.", "exhaustive / exhaust"):
        assert part in text


async def test_says_when_every_word_is_explained(backend: FakeBackend) -> None:
    vocab_id = backend.add("exhausted", "疲れ切った")
    backend.items[vocab_id]["explanation"] = {"point": "x"}

    assert "すべての単語に解説があります" in await list_unexplained_words(backend.api(), 10)


async def test_saves_each_explanation_and_reports_what_is_left(backend: FakeBackend) -> None:
    first = backend.add("exhausted", "疲れ切った")
    backend.add("sleepy", "眠い")

    text = await save_explanations(backend.api(), [_explanation(first), _explanation(99)])

    assert backend.items[first]["explanation"]["point"] == "tired より強い「くたくた」"
    assert "2件中1件を保存しました" in text
    assert "exhausted: 保存しました" in text
    assert "id 99: 失敗" in text
    assert "未作成は残り1語" in text


async def test_saving_needs_the_app_running(backend: FakeBackend) -> None:
    backend.down = True

    with pytest.raises(ToolError, match="接続できません"):
        await save_explanations(backend.api(), [_explanation(1)])
