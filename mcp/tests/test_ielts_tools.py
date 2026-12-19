"""IELTS: Claude writes lessons and prompts, then grades the essays written in the app."""

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from english_app_mcp.ielts_tools import (
    EssayFeedbackInput,
    LessonInput,
    PromptInput,
    add_writing_prompts,
    delete_ielts_lesson,
    grade_essay,
    list_essays,
    list_ielts_lessons,
    list_writing_prompts,
    save_ielts_lesson,
    show_essay,
    show_ielts_lesson,
    update_ielts_lesson,
)
from tests.fake_backend import FakeBackend


@pytest.fixture
def backend() -> FakeBackend:
    return FakeBackend()


LESSON = LessonInput(part="writing_task2", title="Task 2 の基本", body="## 構成\n- 序論")


async def test_a_lesson_is_saved_listed_shown_rewritten_and_deleted(backend: FakeBackend) -> None:
    saved = await save_ielts_lesson(backend.api(), LESSON)
    listed = await list_ielts_lessons(backend.api(), "writing_task2")
    shown = await show_ielts_lesson(backend.api(), 1)
    updated = await update_ielts_lesson(backend.api(), 1, title=None, body="## 新しい構成")
    deleted = await delete_ielts_lesson(backend.api(), 1)

    assert "講義#1「Task 2 の基本」を保存しました" in saved
    assert "Writing Task 2" in saved
    assert "#1 Writing Task 2「Task 2 の基本」" in listed
    assert "## 構成" in shown
    assert "講義#1 を直しました" in updated
    assert "削除しました" in deleted and backend.lessons == {}


async def test_no_lessons_yet(backend: FakeBackend) -> None:
    assert "まだ講義がありません" in await list_ielts_lessons(backend.api(), None)


async def test_updating_a_lesson_needs_something_to_change(backend: FakeBackend) -> None:
    with pytest.raises(ToolError, match="変更する項目"):
        await update_ielts_lesson(backend.api(), 1, title=None, body=None)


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
