"""IELTS: Claude writes prompts, then grades the essays written in the app."""

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from english_app_mcp.ielts_tools import (
    EssayFeedbackInput,
    PromptInput,
    add_writing_prompts,
    grade_essay,
    list_essays,
    list_writing_prompts,
    show_essay,
)
from tests.fake_backend import FakeBackend


@pytest.fixture
def backend() -> FakeBackend:
    return FakeBackend()


async def test_prompts_are_added_and_listed(backend: FakeBackend) -> None:
    added = await add_writing_prompts(
        backend.api(),
        [
            PromptInput(
                part="writing_task2",
                essay_type="opinion",
                prompt="Some people think... To what extent do you agree or disagree?",
            )
        ],
    )
    listed = await list_writing_prompts(backend.api(), "writing_task2")

    assert "お題を1件追加しました" in added
    assert "#1 [opinion] Some people think" in listed


def _feedback() -> EssayFeedbackInput:
    band = {"band": 6, "comment": "理由"}
    return EssayFeedbackInput.model_validate(
        {
            "corrected_text": "Children should start school early.",
            "model_text": "It is often argued that children benefit from starting school early.",
            "comment": "立場は明確",
            "scores": {
                "task_response": band,
                "coherence_cohesion": band,
                "lexical_resource": {"band": 7, "comment": "幅がある"},
                "grammatical_range_accuracy": band,
            },
            "corrections": [
                {
                    "original": "very young",
                    "corrected": "early",
                    "category": "naturalness",
                    "explanation": "自然",
                }
            ],
            "words": [{"role": "suggested", "headword": "drawback", "meaning_ja": "欠点"}],
        }
    )


async def test_submitted_essays_are_listed_shown_and_graded(backend: FakeBackend) -> None:
    essay_id = backend.add_essay("Children should start school very young.", prompt="Discuss.")

    waiting = await list_essays(backend.api(), "submitted")
    shown = await show_essay(backend.api(), essay_id)
    graded = await grade_essay(backend.api(), essay_id, _feedback())

    assert f"#{essay_id}" in waiting and "6語" in waiting and "採点待ち" in waiting
    assert "■ お題\nDiscuss." in shown
    assert "Children should start school very young." in shown
    assert f"エッセイ#{essay_id} を採点して保存しました" in graded
    assert "Overall 6.5（TR 6 / CC 6 / LR 7 / GRA 6）" in graded
    assert "覚えたい表現: drawback" in graded
    assert await list_essays(backend.api(), "submitted") == "採点待ちのエッセイはありません"


async def test_a_missing_essay_is_a_readable_error(backend: FakeBackend) -> None:
    with pytest.raises(ToolError, match="エッセイが見つかりません"):
        await show_essay(backend.api(), 9)
