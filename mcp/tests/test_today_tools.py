"""Claude reads today's menu and the IELTS topics to prepare the day's study."""

import pytest

from english_app_mcp.today_tools import add_topic_words, show_ielts_topics, show_today_menu
from english_app_mcp.tools import WordInput
from tests.fake_backend import FakeBackend


@pytest.fixture
def backend() -> FakeBackend:
    backend = FakeBackend()
    backend.topics = [
        {
            "id": 21,
            "name": "教育",
            "english": "Education",
            "count": 1,
            "new_count": 1,
            "words": [{"id": 5, "kind": "word", "headword": "curriculum"}],
        },
        {
            "id": 22,
            "name": "環境",
            "english": "Environment",
            "count": 0,
            "new_count": 0,
            "words": [],
        },
    ]
    backend.today = {
        "minutes": 30,
        "total_minutes": 28,
        "items": [
            {
                "key": "lesson",
                "title": "英文法",
                "detail": "第1章 1. 文型と語順",
                "minutes": 10,
                "to": "/lessons/1",
                "done": False,
                "hint": "Claude Desktop で「英文法の講義を作って」と頼むと、この講義が書かれます",
            },
            {
                "key": "words",
                "title": "単語",
                "detail": "期限の来た復習 20語",
                "minutes": 8,
                "to": "/study",
                "done": True,
                "hint": None,
            },
        ],
    }
    return backend


async def test_todays_menu_names_what_is_missing_and_the_lesson_numbers(
    backend: FakeBackend,
) -> None:
    text = await show_today_menu(backend.api())

    assert "今日のメニュー（30分・目安28分）" in text
    assert "1. ⬜ 英文法: 第1章 1. 文型と語順（講義#1）" in text
    assert "→ 用意が必要: 英文法の講義を作って" in text
    assert "2. ✅ 単語: 期限の来た復習 20語" in text


async def test_topics_list_their_counts_and_words(backend: FakeBackend) -> None:
    listed = await show_ielts_topics(backend.api(), None)
    one = await show_ielts_topics(backend.api(), 21)

    assert "#21 教育（Education）1語・未学習1語" in listed
    assert "#22 環境（Environment）0語" in listed
    assert "curriculum" in one and "環境" not in one


async def test_words_are_added_to_a_topic(backend: FakeBackend) -> None:
    text = await add_topic_words(
        backend.api(),
        22,
        [
            WordInput(
                headword="emission",
                meaning_ja="排出",
                cefr="B2",
                example_sentence="Carbon emissions must be cut.",
                example_translation="炭素排出は削減されなければならない。",
            )
        ],
    )

    assert "「環境」に1語を登録しました: emission" in text
    assert backend.topic_posts == [(22, ["emission"])]


async def test_a_weekly_review_is_saved_and_read_back(backend: FakeBackend) -> None:
    from english_app_mcp.today_tools import save_weekly_review, show_weekly_reviews

    saved = await save_weekly_review(backend.api(), "冠詞のミスが多い", "冠詞と時制を重点的に")
    shown = await show_weekly_reviews(backend.api(), 4)

    assert "2026-10-11 の週の振り返りを保存しました" in saved
    assert "来週の重点: 冠詞と時制を重点的に" in saved
    assert "■ 2026-10-11 の週" in shown and "冠詞のミスが多い" in shown


async def test_no_reviews_yet(backend: FakeBackend) -> None:
    from english_app_mcp.today_tools import show_weekly_reviews

    assert "まだ振り返りがありません" in await show_weekly_reviews(backend.api(), 4)
