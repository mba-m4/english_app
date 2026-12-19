"""IELTS course tools: Claude writes lessons and prompts, and grades essays written in the app."""

from typing import Annotated, Any, Literal

from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field

from english_app_mcp.client import VocabApi
from english_app_mcp.tools import (
    CorrectionInput,
    DiaryWordInput,
    IeltsScores,
    ModelNoteInput,
    _bands,
    _call,
    _diary_words,
)

IeltsPart = Literal[
    "writing_task1",
    "writing_task2",
    "reading_section1",
    "reading_section2",
    "reading_section3",
    "listening_part1",
    "listening_part2",
    "listening_part3",
    "listening_part4",
    "speaking_part1",
    "speaking_part2",
    "speaking_part3",
]
WritingPart = Literal["writing_task1", "writing_task2"]

PART_LABELS: dict[str, str] = {
    "writing_task1": "Writing Task 1",
    "writing_task2": "Writing Task 2",
    "reading_section1": "Reading Section 1",
    "reading_section2": "Reading Section 2",
    "reading_section3": "Reading Section 3",
    "listening_part1": "Listening Part 1",
    "listening_part2": "Listening Part 2",
    "listening_part3": "Listening Part 3",
    "listening_part4": "Listening Part 4",
    "speaking_part1": "Speaking Part 1",
    "speaking_part2": "Speaking Part 2",
    "speaking_part3": "Speaking Part 3",
}


class LessonInput(BaseModel):
    part: Annotated[IeltsPart, Field(description="どのパートの講義か")]
    title: Annotated[str, Field(min_length=1, description="講義のタイトル（日本語）")]
    body: Annotated[
        str,
        Field(min_length=1, description="講義の本文（Markdown。見出し・箇条書き・太字・表）"),
    ]


class PromptInput(BaseModel):
    part: Annotated[WritingPart, Field(description="writing_task2（エッセイ）など")]
    essay_type: Annotated[
        str,
        Field(
            description="Task 2 の型: opinion / discussion / advantages / problem_solution / "
            "two_part。Task 1 は手紙の種類（formal / semi_formal / informal）"
        ),
    ] = ""
    prompt: Annotated[str, Field(min_length=1, description="本番と同じ形の英語の問題文")]


class EssayFeedbackInput(BaseModel):
    corrected_text: Annotated[
        str, Field(min_length=1, description="添削後のエッセイ（書き手の構成と主張を活かす）")
    ]
    model_text: Annotated[
        str, Field(min_length=1, description="同じお題で、目標より少し上のバンドのお手本")
    ]
    model_translation: Annotated[str, Field(description="お手本の日本語訳")] = ""
    comment: Annotated[
        str, Field(description="総評（良かった点と、次のバンドに上がるための1〜3点、日本語）")
    ] = ""
    scores: IeltsScores
    corrections: Annotated[list[CorrectionInput], Field(description="直した箇所の一覧")] = []
    model_notes: Annotated[
        list[ModelNoteInput], Field(description="お手本が添削版より良い点（2〜5個）")
    ] = []
    words: Annotated[
        list[DiaryWordInput], Field(description="単語帳に自動登録する語（used と suggested）")
    ] = []


def _part(part: str) -> str:
    return PART_LABELS.get(part, part)


async def save_ielts_lesson(api: VocabApi, lesson: LessonInput) -> str:
    saved = await _call(
        lambda: api.create_ielts_lesson(lesson.model_dump()), "講義を保存できませんでした"
    )
    return (
        f"講義#{saved['id']}「{saved['title']}」を保存しました（{_part(saved['part'])}）。"
        "アプリの IELTS コースから読めます"
    )


async def list_ielts_lessons(api: VocabApi, part: IeltsPart | None) -> str:
    lessons = await _call(lambda: api.ielts_lessons(part), "講義を取得できませんでした")
    if not lessons:
        return "まだ講義がありません"
    return "\n".join(f"#{x['id']} {_part(x['part'])}「{x['title']}」" for x in lessons)


async def show_ielts_lesson(api: VocabApi, lesson_id: int) -> str:
    lesson = await _call(lambda: api.ielts_lesson(lesson_id), "講義を取得できませんでした")
    return f"講義#{lesson['id']} {_part(lesson['part'])}「{lesson['title']}」\n\n{lesson['body']}"


async def update_ielts_lesson(
    api: VocabApi, lesson_id: int, *, title: str | None, body: str | None
) -> str:
    changes = {k: v for k, v in {"title": title, "body": body}.items() if v}
    if not changes:
        raise ToolError("変更する項目（title か body）を指定してください")
    lesson = await _call(
        lambda: api.update_ielts_lesson(lesson_id, changes), "講義を直せませんでした"
    )
    return f"講義#{lesson['id']} を直しました（「{lesson['title']}」）"


async def delete_ielts_lesson(api: VocabApi, lesson_id: int) -> str:
    await _call(lambda: api.delete_ielts_lesson(lesson_id), "講義を削除できませんでした")
    return f"講義#{lesson_id} を削除しました"


async def add_writing_prompts(api: VocabApi, prompts: list[PromptInput]) -> str:
    added = await _call(
        lambda: api.add_writing_prompts([p.model_dump() for p in prompts]),
        "お題を追加できませんでした",
    )
    return f"お題を{len(added)}件追加しました。アプリの IELTS コースで選んで書けます"


def _prompt_line(prompt: dict[str, Any]) -> str:
    kind = f"[{prompt['essay_type']}] " if prompt["essay_type"] else ""
    written = f"（{prompt['essay_count']}回書いた）" if prompt.get("essay_count") else ""
    return f"#{prompt['id']} {kind}{prompt['prompt']}{written}"


async def list_writing_prompts(api: VocabApi, part: WritingPart | None) -> str:
    prompts = await _call(lambda: api.writing_prompts(part), "お題を取得できませんでした")
    if not prompts:
        return "まだお題がありません"
    return "\n".join(_prompt_line(p) for p in prompts)


async def list_essays(api: VocabApi, status: Literal["submitted", "graded"] | None) -> str:
    essays = await _call(lambda: api.essays(status), "エッセイを取得できませんでした")
    if not essays:
        return (
            "採点待ちのエッセイはありません"
            if status == "submitted"
            else "まだエッセイがありません"
        )
    lines = []
    for e in essays:
        band = "採点待ち" if e["overall_band"] is None else f"Overall {e['overall_band']:.1f}"
        prompt = e["prompt"] if len(e["prompt"]) <= 60 else e["prompt"][:59] + "…"
        lines.append(f"#{e['id']} {_part(e['part'])} {e['word_count']}語・{band} — {prompt}")
    return "\n".join(lines)


def _describe_essay(essay: dict[str, Any]) -> str:
    minutes = f"・{round(essay['seconds_spent'] / 60)}分" if essay.get("seconds_spent") else ""
    lines = [
        f"エッセイ#{essay['id']} {_part(essay['part'])}（{essay['word_count']}語{minutes}）",
        f"■ お題\n{essay['prompt']}",
        f"■ 書いた英文\n{essay['text']}",
    ]
    feedback = essay["feedback"]
    if feedback is None:
        lines.append("（まだ採点していません）")
        return "\n".join(lines)
    lines += [_bands(feedback), f"■ 添削後\n{feedback['corrected_text']}"]
    lines += [
        f"・{c['original']} → {c['corrected']}（{c['category']}）: {c['explanation']}"
        for c in feedback["corrections"]
    ]
    lines.append(f"■ お手本\n{feedback['model_text']}")
    if feedback["comment"]:
        lines.append(f"■ 総評\n{feedback['comment']}")
    return "\n".join([*lines, *_diary_words(essay)])


async def show_essay(api: VocabApi, essay_id: int) -> str:
    essay = await _call(lambda: api.essay(essay_id), "エッセイを取得できませんでした")
    return _describe_essay(essay)


async def grade_essay(api: VocabApi, essay_id: int, feedback: EssayFeedbackInput) -> str:
    essay = await _call(
        lambda: api.grade_essay(essay_id, feedback.model_dump(mode="json", exclude_none=True)),
        "採点を保存できませんでした",
    )
    lines = [f"エッセイ#{essay['id']} を採点して保存しました", _bands(essay["feedback"])]
    lines += _diary_words(essay)
    if essay["words"]:
        lines.append(f"→ {len(essay['words'])}語を単語帳に登録しました（例文はこのエッセイの文）")
    return "\n".join(lines)
