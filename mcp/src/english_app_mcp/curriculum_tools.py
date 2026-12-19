"""Syllabus tools: Claude fills the lesson slots of a course in order, and adds remedials."""

from typing import Any, Literal

from mcp.server.mcpserver.exceptions import ToolError

from english_app_mcp.client import VocabApi
from english_app_mcp.tools import _call

Course = Literal["grammar", "ielts"]


def _state(lesson: dict[str, Any]) -> str:
    if lesson["read"]:
        return "既読"
    return "作成済み" if lesson["written"] else "未作成"


async def show_syllabus(api: VocabApi, course: Course) -> str:
    syllabus = await _call(lambda: api.syllabus(course), "目次を取得できませんでした")
    lines = []
    for chapter in syllabus["chapters"]:
        heading = chapter["label"]
        if heading != chapter["title"]:
            heading = f"{heading} {chapter['title']}"
        lines.append(f"{heading}（章#{chapter['id']}）")
        if not chapter["lessons"]:
            lines.append("  （まだ講義なし）")
        for lesson in chapter["lessons"]:
            focus = "★" if lesson["focus"] else ""
            cefr = f"（{lesson['cefr']}）" if lesson["cefr"] else ""
            name = f"{focus}{lesson['title']}{cefr}"
            lines.append(f"  #{lesson['id']} {lesson['label']} {name}{_state(lesson)}")
    return "\n".join(lines)


def _slot(lesson: dict[str, Any]) -> str:
    cefr = f"（{lesson['cefr']}）" if lesson["cefr"] else ""
    lines = [
        f"#{lesson['id']} {lesson['label']} {lesson['title']}{cefr} — 章: {lesson['chapter_title']}"
    ]
    if lesson["goal"]:
        lines.append(f"  目的: {lesson['goal']}")
    return "\n".join(lines)


async def next_lessons_to_write(api: VocabApi, course: Course, limit: int) -> str:
    lessons = await _call(
        lambda: api.lessons(course, written=False, limit=limit), "講義を取得できませんでした"
    )
    if not lessons:
        return "すべての講義が書けています"
    return "\n".join(_slot(lesson) for lesson in lessons)


def _name(lesson: dict[str, Any]) -> str:
    return f"講義#{lesson['id']} {lesson['label']} {lesson['title']}"


async def show_lesson(api: VocabApi, lesson_id: int) -> str:
    lesson = await _call(lambda: api.lesson(lesson_id), "講義を取得できませんでした")
    lines = [_name(lesson), f"章: {lesson['chapter_title']}"]
    if lesson["goal"]:
        lines.append(f"目的: {lesson['goal']}")
    lines.append("")
    lines.append(lesson["body"] or "（まだ本文がありません）")
    if lesson["notes"]:
        lines += ["", "■ 補足・Q&A", lesson["notes"]]
    return "\n".join(lines)


async def write_lesson(api: VocabApi, lesson_id: int, body: str) -> str:
    lesson = await _call(
        lambda: api.update_lesson(lesson_id, {"body": body}), "講義を保存できませんでした"
    )
    return f"{_name(lesson)} を書きました。アプリで読めます"


async def add_lesson(
    api: VocabApi,
    chapter_id: int,
    *,
    title: str,
    cefr: str | None,
    goal: str,
    after_lesson_id: int | None,
) -> str:
    data = {"title": title, "cefr": cefr, "goal": goal, "after_lesson_id": after_lesson_id}
    lesson = await _call(
        lambda: api.add_lesson(chapter_id, {k: v for k, v in data.items() if v is not None}),
        "講義を追加できませんでした",
    )
    return f"{_name(lesson)} を追加しました（本文は write_lesson で書きます）"


async def update_lesson(
    api: VocabApi, lesson_id: int, *, title: str | None, cefr: str | None, goal: str | None
) -> str:
    changes = {k: v for k, v in {"title": title, "cefr": cefr, "goal": goal}.items() if v}
    if not changes:
        raise ToolError("変更する項目（title・cefr・goal）を指定してください")
    lesson = await _call(lambda: api.update_lesson(lesson_id, changes), "講義を直せませんでした")
    return f"講義#{lesson['id']} を直しました（{lesson['label']} {lesson['title']}）"


async def move_lesson(
    api: VocabApi, lesson_id: int, *, position: int, chapter_id: int | None
) -> str:
    move: dict[str, Any] = {"position": position - 1}
    if chapter_id is not None:
        move["chapter_id"] = chapter_id
    lesson = await _call(lambda: api.move_lesson(lesson_id, move), "講義を移せませんでした")
    return f"{_name(lesson)} に移しました"


async def delete_lesson(api: VocabApi, lesson_id: int) -> str:
    await _call(lambda: api.delete_lesson(lesson_id), "講義を削除できませんでした")
    return f"講義#{lesson_id} を削除しました"


async def add_lesson_note(api: VocabApi, lesson_id: int, question: str, answer: str) -> str:
    lesson = await _call(
        lambda: api.add_lesson_note(lesson_id, {"question": question, "answer": answer}),
        "補足を追加できませんでした",
    )
    return f"講義#{lesson['id']} に補足を追加しました（{lesson['label']} {lesson['title']}）"
