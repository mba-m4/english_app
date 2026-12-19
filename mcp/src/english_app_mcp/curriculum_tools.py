"""Syllabus tools: Claude fills the lesson slots of a course in order, and adds remedials."""

from typing import Annotated, Any, Literal

from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field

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


KIND_LABELS = {
    "choice": "選択",
    "fill": "穴埋め",
    "correct": "誤文訂正",
    "reorder": "並べ替え",
    "transform": "書き換え",
}


class ExerciseInput(BaseModel):
    kind: Annotated[
        Literal["choice", "fill", "correct", "reorder", "transform"],
        Field(
            description="choice: 選択 / fill: 穴埋め（入力）/ correct: 誤文訂正 / "
            "reorder: 並べ替え / transform: 書き換え"
        ),
    ]
    prompt: Annotated[
        str,
        Field(
            min_length=1,
            description="問題文。choice・fill は空欄を ___ で、correct は誤りを含む文そのもの、"
            "reorder は日本語訳、transform は指示と元の文（例: 受動態に: They built…）",
        ),
    ]
    choices: Annotated[
        list[str],
        Field(description="choice は選択肢（3〜4個）、reorder は正しい順の語句（4〜7個）"),
    ] = []
    answers: Annotated[
        list[str],
        Field(
            min_length=1,
            description="正解として認めるもの全部（最初のものを表示）。fill は空欄の語、"
            "correct・reorder・transform は文全体。言い方の違う正解も入れる",
        ),
    ]
    explanation: Annotated[str, Field(description="なぜその答えか（日本語、1〜2文）")] = ""
    origin: Annotated[
        str,
        Field(
            description="ユーザーの実際の間違いから作ったとき、その出どころ（例: 12/18 の日記より）"
        ),
    ] = ""


def _exercise_line(e: dict[str, Any]) -> str:
    choices = f"（{' / '.join(e['choices'])}）" if e["kind"] == "choice" else ""
    origin = f"（{e['origin']}）" if e.get("origin") else ""
    answer = e["answers"][0] if e.get("answers") else ""
    return f"問#{e['id']} [{KIND_LABELS[e['kind']]}] {e['prompt']}{choices} → {answer}{origin}"


async def show_exercises(api: VocabApi, lesson_id: int) -> str:
    exercises = await _call(lambda: api.exercises(lesson_id), "確認問題を取得できませんでした")
    if not exercises:
        return f"講義#{lesson_id} にはまだ確認問題がありません"
    return "\n".join(_exercise_line(e) for e in exercises)


async def add_exercises(api: VocabApi, lesson_id: int, exercises: list[ExerciseInput]) -> str:
    added = await _call(
        lambda: api.add_exercises(lesson_id, [e.model_dump() for e in exercises]),
        "確認問題を追加できませんでした",
    )
    return (
        f"講義#{lesson_id} に確認問題を{len(added)}問追加しました。アプリの講義ページから解けます"
    )


async def update_exercise(
    api: VocabApi, exercise_id: int, *, answers: list[str] | None, explanation: str | None
) -> str:
    changes: dict[str, Any] = {}
    if answers:
        changes["answers"] = answers
    if explanation:
        changes["explanation"] = explanation
    if not changes:
        raise ToolError("変更する項目（answers か explanation）を指定してください")
    await _call(lambda: api.update_exercise(exercise_id, changes), "問題を直せませんでした")
    return f"問#{exercise_id} を直しました"


async def delete_exercise(api: VocabApi, exercise_id: int) -> str:
    await _call(lambda: api.delete_exercise(exercise_id), "問題を削除できませんでした")
    return f"問#{exercise_id} を削除しました"


async def show_weak_points(api: VocabApi) -> str:
    points = await _call(api.weak_points, "弱点を取得できませんでした")
    if not points:
        return "まだ記録がありません（確認問題を解くか、日記の添削で講義番号が付くと集計されます）"
    return "\n".join(
        f"#{p['lesson']['id']} {p['lesson']['label']} {p['lesson']['title']}: "
        f"確認問題 {p['attempts']}回中{p['misses']}回ミス・添削 {p['corrections']}件"
        for p in points
    )
