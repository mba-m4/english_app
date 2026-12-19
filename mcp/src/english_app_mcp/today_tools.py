"""Today's menu and the IELTS topic words, for Claude to prepare the day's study."""

import re
from typing import Any

from english_app_mcp.client import VocabApi
from english_app_mcp.tools import WordInput, _call


def _menu_line(i: int, item: dict[str, Any]) -> list[str]:
    mark = "✅" if item["done"] else "⬜"
    lesson = re.fullmatch(r"/lessons/(\d+)", item["to"] or "")
    ref = f"（講義#{lesson.group(1)}）" if lesson else ""
    lines = [f"{i}. {mark} {item['title']}: {item['detail']}{ref}（{item['minutes']}分）"]
    if item["hint"] and not item["done"]:
        asked = re.search(r"「(.+?)」", item["hint"])
        lines.append(f"   → 用意が必要: {asked.group(1) if asked else item['hint']}")
    return lines


async def show_today_menu(api: VocabApi) -> str:
    menu = await _call(api.today, "今日のメニューを取得できませんでした")
    lines = [f"今日のメニュー（{menu['minutes']}分・目安{menu['total_minutes']}分）"]
    for i, item in enumerate(menu["items"], start=1):
        lines += _menu_line(i, item)
    return "\n".join(lines)


async def show_ielts_topics(api: VocabApi, topic_id: int | None) -> str:
    topics = await _call(api.topics, "話題を取得できませんでした")
    if topic_id is not None:
        topics = [t for t in topics if t["id"] == topic_id]
    lines = []
    for t in topics:
        new = f"・未学習{t['new_count']}語" if t["new_count"] else ""
        lines.append(f"#{t['id']} {t['name']}（{t['english']}）{t['count']}語{new}")
        if topic_id is not None and t["words"]:
            lines.append("  " + ", ".join(w["headword"] for w in t["words"]))
    return "\n".join(lines) or "その話題はありません"


async def add_topic_words(api: VocabApi, topic_id: int, words: list[WordInput]) -> str:
    topics = await _call(api.topics, "話題を取得できませんでした")
    name = next((t["name"] for t in topics if t["id"] == topic_id), f"#{topic_id}")
    added = await _call(
        lambda: api.add_topic_words(topic_id, [w.model_dump(exclude_none=True) for w in words]),
        "語彙を登録できませんでした",
    )
    headwords = ", ".join(w["headword"] for w in added)
    return f"「{name}」に{len(added)}語を登録しました: {headwords}"


async def save_weekly_review(api: VocabApi, summary: str, focus: str) -> str:
    review = await _call(lambda: api.save_review(summary, focus), "振り返りを保存できませんでした")
    lines = [
        f"{review['week_end']} の週の振り返りを保存しました（今日のメニューにチェックが付きます）"
    ]
    if review["focus"]:
        lines.append(f"来週の重点: {review['focus']}")
    return "\n".join(lines)


async def show_weekly_reviews(api: VocabApi, limit: int) -> str:
    reviews = await _call(lambda: api.reviews(limit), "振り返りを取得できませんでした")
    if not reviews:
        return "まだ振り返りがありません"
    blocks = []
    for r in reviews:
        focus = f"\n来週の重点: {r['focus']}" if r["focus"] else ""
        blocks.append(
            f"■ {r['week_end']} の週（{r['reviewed_on']} に振り返り）\n{r['summary']}{focus}"
        )
    return "\n\n".join(blocks)
