"""Claude fills the syllabus's lesson slots in order and adds remedials to its own chapter."""

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from english_app_mcp.curriculum_tools import (
    add_lesson,
    add_lesson_note,
    delete_lesson,
    move_lesson,
    next_lessons_to_write,
    show_lesson,
    show_syllabus,
    update_lesson,
    write_lesson,
)
from tests.fake_backend import FakeBackend


@pytest.fixture
def backend() -> FakeBackend:
    backend = FakeBackend()
    backend.add_chapter(
        "grammar", "文の基本", [("文型と語順", "A2", False), ("主語と動詞の一致", "B1", True)]
    )
    backend.add_chapter("grammar", "時制", [("現在完了", "B1", True)])
    backend.add_chapter("grammar", "あなた専用", [], key="personal")
    return backend


async def test_the_syllabus_shows_each_slot_with_its_id_and_state(backend: FakeBackend) -> None:
    backend.lessons[1]["body"] = "## SVO"
    backend.lessons[1]["read"] = True

    text = await show_syllabus(backend.api(), "grammar")

    assert "第1章 文の基本（章#1）" in text
    assert "#1 1. 文型と語順（A2）既読" in text
    assert "#2 2. ★主語と動詞の一致（B1）未作成" in text
    assert "第2章 時制（章#2）" in text and "#3 3. ★現在完了（B1）未作成" in text
    assert "あなた専用（章#3）" in text and "（まだ講義なし）" in text


async def test_the_next_slots_to_write_come_in_order_with_what_they_cover(
    backend: FakeBackend,
) -> None:
    backend.lessons[1]["body"] = "## SVO"
    backend.lessons[2]["goal"] = "three people is → are"

    text = await next_lessons_to_write(backend.api(), "grammar", 2)

    assert text.index("#2 第1章 2. 主語と動詞の一致") < text.index("#3 第2章 3. 現在完了")
    assert "目的: three people is → are" in text
    assert "#1 " not in text


async def test_nothing_left_to_write(backend: FakeBackend) -> None:
    for lesson in backend.lessons.values():
        lesson["body"] = "done"

    assert "すべての講義が書けています" in await next_lessons_to_write(backend.api(), "grammar", 3)


async def test_a_slot_is_written_then_shown(backend: FakeBackend) -> None:
    written = await write_lesson(backend.api(), 2, "## 主語と動詞の一致\n- everyone は単数")
    shown = await show_lesson(backend.api(), 2)

    assert "講義#2 第1章 2. 主語と動詞の一致 を書きました" in written
    assert "everyone は単数" in shown and "第1章 2." in shown


async def test_an_empty_slot_says_so(backend: FakeBackend) -> None:
    assert "（まだ本文がありません）" in await show_lesson(backend.api(), 3)


async def test_a_remedial_lesson_goes_into_the_personal_chapter(backend: FakeBackend) -> None:
    text = await add_lesson(
        backend.api(),
        3,
        title="日記に多い冠詞の抜け",
        cefr="B1",
        goal="a/the",
        after_lesson_id=None,
    )

    assert "講義#4 あなた専用 1. 日記に多い冠詞の抜け を追加しました" in text
    assert backend.lessons[4]["goal"] == "a/the"


async def test_a_slot_is_renamed_moved_and_deleted(backend: FakeBackend) -> None:
    renamed = await update_lesson(backend.api(), 1, title="文型", cefr=None, goal="5文型")
    moved = await move_lesson(backend.api(), 1, position=2, chapter_id=None)
    deleted = await delete_lesson(backend.api(), 3)

    assert "講義#1 を直しました" in renamed and backend.lessons[1]["title"] == "文型"
    assert "第1章 2. 文型" in moved
    assert "講義#3 を削除しました" in deleted and 3 not in backend.lessons


async def test_renaming_needs_something_to_change(backend: FakeBackend) -> None:
    with pytest.raises(ToolError, match="変更する項目"):
        await update_lesson(backend.api(), 1, title=None, cefr=None, goal=None)


async def test_a_question_is_kept_with_the_lesson(backend: FakeBackend) -> None:
    text = await add_lesson_note(backend.api(), 1, "SVOC って？", "make me happy の形")

    assert "講義#1 に補足を追加しました" in text
    assert "SVOC って？" in backend.lessons[1]["notes"]


async def test_a_missing_lesson_is_a_readable_error(backend: FakeBackend) -> None:
    with pytest.raises(ToolError, match="講義が見つかりません"):
        await show_lesson(backend.api(), 99)


async def test_exercises_are_added_listed_fixed_and_removed(backend: FakeBackend) -> None:
    from english_app_mcp.curriculum_tools import (
        ExerciseInput,
        add_exercises,
        delete_exercise,
        show_exercises,
        update_exercise,
    )

    added = await add_exercises(
        backend.api(),
        2,
        [
            ExerciseInput(
                kind="choice", prompt="Everyone ___ here.", choices=["is", "are"], answers=["is"]
            ),
            ExerciseInput(
                kind="correct",
                prompt="There is many people.",
                answers=["There are many people."],
                origin="12/18 の日記より",
            ),
        ],
    )
    listed = await show_exercises(backend.api(), 2)
    fixed = await update_exercise(backend.api(), 1, answers=["is", "'s"], explanation=None)
    removed = await delete_exercise(backend.api(), 2)

    assert "講義#2 に確認問題を2問追加しました" in added
    assert "問#1 [選択] Everyone ___ here.（is / are） → is" in listed
    assert (
        "問#2 [誤文訂正] There is many people. → There are many people.（12/18 の日記より）"
        in listed
    )
    assert "問#1 を直しました" in fixed
    assert "問#2 を削除しました" in removed and list(backend.exercises) == [1]


async def test_weak_points_list_the_lessons_that_go_wrong(backend: FakeBackend) -> None:
    from english_app_mcp.curriculum_tools import show_weak_points

    backend.weak = [
        {
            "lesson": {"id": 2, "label": "第1章 2.", "title": "主語と動詞の一致"},
            "attempts": 5,
            "misses": 3,
            "corrections": 2,
        }
    ]

    text = await show_weak_points(backend.api())

    assert "#2 第1章 2. 主語と動詞の一致: 確認問題 5回中3回ミス・添削 2件" in text
