"""The diary, saved by Claude after correcting it in the conversation."""

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from english_app_mcp.tools import (
    DiaryInput,
    DiaryUpdateInput,
    delete_diary,
    list_diaries,
    save_diary,
    show_diary,
    update_diary,
)
from tests.fake_backend import FakeBackend


@pytest.fixture
def backend() -> FakeBackend:
    return FakeBackend()


def _band(band: int) -> dict[str, object]:
    return {"band": band, "comment": "ok"}


DIARY = DiaryInput.model_validate(
    {
        "written_on": "2026-12-07",
        "original_text": "Today I go to the park.",
        "corrected_text": "Today I went to the park.",
        "model_text": "I spent the afternoon at the park.",
        "model_translation": "午後は公園で過ごした。",
        "comment": "時制に注意",
        "scores": {
            "task_response": _band(6),
            "coherence_cohesion": _band(6),
            "lexical_resource": _band(5),
            "grammatical_range_accuracy": _band(6),
        },
        "corrections": [
            {"original": "go", "corrected": "went", "category": "grammar", "explanation": "過去"}
        ],
        "model_notes": [
            {
                "corrected": "Today I went to the park.",
                "model": "I spent the afternoon at the park.",
                "explanation": "spend で過ごし方まで伝わる",
            }
        ],
        "words": [
            {"role": "used", "headword": "park", "meaning_ja": "公園"},
            {"role": "suggested", "headword": "spend", "meaning_ja": "過ごす"},
        ],
    }
)


async def test_save_diary_reports_the_band_and_the_words_registered(backend: FakeBackend) -> None:
    text = await save_diary(backend.api(), DIARY)

    assert "2026-12-07 の日記を保存しました" in text
    assert "Overall 6.0" in text
    assert "使った単語: park" in text and "覚えたい表現: spend" in text
    assert backend.diaries[1]["words"][1]["headword"] == "spend"


async def test_list_and_show_diaries(backend: FakeBackend) -> None:
    await save_diary(backend.api(), DIARY)

    listed = await list_diaries(backend.api())
    shown = await show_diary(backend.api(), 1)

    assert "#1 2026-12-07 Overall 6.0" in listed
    for part in (
        "Today I go to the park.",
        "Today I went to the park.",
        "go → went",
        "LR 5",
        "■ 添削版との違い",
        "→ I spent the afternoon at the park.: spend で過ごし方まで伝わる",
    ):
        assert part in shown


async def test_no_diaries_yet(backend: FakeBackend) -> None:
    assert "まだ日記がありません" in await list_diaries(backend.api())


async def test_update_and_delete_a_diary(backend: FakeBackend) -> None:
    await save_diary(backend.api(), DIARY)

    updated = await update_diary(
        backend.api(), 1, DiaryUpdateInput(model_translation="公園で午後を過ごした。")
    )
    deleted = await delete_diary(backend.api(), 1)

    assert "直しました" in updated and "公園で午後を過ごした。" in updated
    assert "削除しました" in deleted and backend.diaries == {}


async def test_update_needs_something_to_change(backend: FakeBackend) -> None:
    with pytest.raises(ToolError, match="変更する項目"):
        await update_diary(backend.api(), 1, DiaryUpdateInput())


async def test_a_missing_diary_is_a_readable_error(backend: FakeBackend) -> None:
    with pytest.raises(ToolError, match="日記が見つかりません"):
        await show_diary(backend.api(), 9)


async def test_why_the_ai_version_is_better_is_added_to_a_saved_diary(
    backend: FakeBackend,
) -> None:
    await save_diary(backend.api(), DIARY.model_copy(update={"model_notes": []}))

    changes = DiaryUpdateInput.model_validate(
        {"model_notes": [{"model": "the afternoon", "explanation": "時間の幅が伝わる"}]}
    )
    updated = await update_diary(backend.api(), 1, changes)

    assert "＋ the afternoon: 時間の幅が伝わる" in updated
    assert backend.diaries[1]["model_notes"][0]["corrected"] == ""
