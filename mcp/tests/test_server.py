from contextlib import nullcontext

import pytest
from mcp import Client
from mcp.server.mcpserver import MCPServer
from mcp.types import TextContent, Tool

from english_app_mcp.server import build_server
from tests.fake_backend import FakeBackend


@pytest.fixture
def backend() -> FakeBackend:
    return FakeBackend()


@pytest.fixture
def server(backend: FakeBackend) -> MCPServer:
    return build_server(lambda: nullcontext(backend.api()))


async def tools_by_name(server: MCPServer) -> dict[str, Tool]:
    async with Client(server) as client:
        return {tool.name: tool for tool in (await client.list_tools()).tools}


async def test_offers_exactly_these_tools(server: MCPServer) -> None:
    assert set(await tools_by_name(server)) == {
        "register_word",
        "register_words",
        "search_words",
        "show_word",
        "update_word",
        "update_meaning",
        "delete_meaning",
        "update_example",
        "delete_example",
        "delete_word",
        "list_unexplained_words",
        "save_explanations",
        "save_diary",
        "list_diaries",
        "show_diary",
        "update_diary",
        "delete_diary",
        "show_syllabus",
        "next_lessons_to_write",
        "show_lesson",
        "write_lesson",
        "add_lesson",
        "update_lesson",
        "move_lesson",
        "delete_lesson",
        "add_lesson_note",
        "add_exercises",
        "show_exercises",
        "update_exercise",
        "delete_exercise",
        "show_weak_points",
        "show_today_menu",
        "show_ielts_topics",
        "add_topic_words",
        "save_weekly_review",
        "show_weekly_reviews",
        "add_writing_prompts",
        "list_writing_prompts",
        "list_essays",
        "show_essay",
        "grade_essay",
    }


async def test_register_word_description_sets_the_ground_rules(server: MCPServer) -> None:
    tool = (await tools_by_name(server))["register_word"]
    description = tool.description or ""

    assert "ユーザーが頼んだ" in description  # only when asked or agreed
    assert "辞書形" in description
    assert "tired" in description  # participle adjectives stay as they are
    assert "idiom" in description and "句動詞" in description
    assert "the" in description  # skip trivial function words
    assert "会話" in description and "例文" in description
    assert set(tool.input_schema["required"]) == {"headword", "meaning_ja"}
    assert tool.input_schema["properties"]["cefr"]["anyOf"][0]["enum"] == [
        "A1",
        "A2",
        "B1",
        "B2",
        "C1",
        "C2",
    ]


async def test_search_is_marked_read_only(server: MCPServer) -> None:
    tools = await tools_by_name(server)
    search = tools["search_words"].annotations
    register = tools["register_word"].annotations
    assert search is not None and search.read_only_hint is True
    assert register is not None and register.destructive_hint is False


async def test_register_word_end_to_end(server: MCPServer, backend: FakeBackend) -> None:
    async with Client(server) as client:
        result = await client.call_tool(
            "register_word",
            {
                "headword": "tired",
                "meaning_ja": "疲れた",
                "part_of_speech": "形容詞",
                "cefr": "A2",
                "example_sentence": "I'm so tired today.",
                "example_translation": "今日はすごく疲れた。",
            },
        )

    assert not result.is_error
    content = result.content[0]
    assert isinstance(content, TextContent) and "新規登録" in content.text
    assert backend.posts[0]["kind"] == "word"


async def test_register_words_end_to_end(server: MCPServer, backend: FakeBackend) -> None:
    async with Client(server) as client:
        result = await client.call_tool(
            "register_words",
            {
                "words": [
                    {"headword": "tired", "meaning_ja": "疲れた"},
                    {"headword": "give up", "meaning_ja": "諦める", "kind": "idiom"},
                ]
            },
        )

    assert not result.is_error
    assert [p["headword"] for p in backend.posts] == ["tired", "give up"]


async def test_search_words_end_to_end(server: MCPServer, backend: FakeBackend) -> None:
    backend.add("tired", "疲れた", cefr="A2")
    async with Client(server) as client:
        result = await client.call_tool("search_words", {"query": "tired"})

    content = result.content[0]
    assert isinstance(content, TextContent) and "tired" in content.text


async def test_backend_down_is_a_readable_error(server: MCPServer, backend: FakeBackend) -> None:
    backend.down = True
    async with Client(server) as client:
        result = await client.call_tool("search_words", {"query": "tired"})

    assert result.is_error
    content = result.content[0]
    assert isinstance(content, TextContent)
    assert "英単語アプリのサーバー" in content.text
    assert "Traceback" not in content.text


async def test_explanations_are_written_and_saved_end_to_end(
    server: MCPServer, backend: FakeBackend
) -> None:
    vocab_id = backend.add("exhausted", "疲れ切った", sentence="I'm exhausted.")
    async with Client(server) as client:
        listed = await client.call_tool("list_unexplained_words", {"limit": 5})
        saved = await client.call_tool(
            "save_explanations",
            {"explanations": [{"vocab_id": vocab_id, "point": "くたくた", "usage": "補語で使う"}]},
        )
        tools = {t.name: t for t in (await client.list_tools()).tools}

    assert isinstance(listed.content[0], TextContent) and "exhausted" in listed.content[0].text
    assert not saved.is_error
    assert backend.items[vocab_id]["explanation"]["point"] == "くたくた"
    # The tool tells Claude how to write them, as the app's own AI is told.
    description = tools["save_explanations"].description or ""
    assert "日本語" in description and "辞書にない" in description


async def test_save_diary_end_to_end_with_the_scoring_guide(
    server: MCPServer, backend: FakeBackend
) -> None:
    band = {"band": 6, "comment": ""}
    async with Client(server) as client:
        result = await client.call_tool(
            "save_diary",
            {
                "diary": {
                    "original_text": "I go park.",
                    "corrected_text": "I went to the park.",
                    "model_text": "I went to the park.",
                    "scores": {
                        "task_response": band,
                        "coherence_cohesion": band,
                        "lexical_resource": band,
                        "grammatical_range_accuracy": band,
                    },
                }
            },
        )
        tools = {t.name: t for t in (await client.list_tools()).tools}

    assert not result.is_error
    assert backend.diaries[1]["original_text"] == "I go park."
    description = tools["save_diary"].description or ""
    assert "IELTS" in description and "Task Response" in description
    assert "単語帳に自動で登録" in description


async def test_ielts_tools_carry_the_task_2_rubric_and_lesson_guide(
    server: MCPServer, backend: FakeBackend
) -> None:
    essay_id = backend.add_essay("Children should start school early.")
    band = {"band": 6, "comment": ""}
    async with Client(server) as client:
        tools = {t.name: t for t in (await client.list_tools()).tools}
        result = await client.call_tool(
            "grade_essay",
            {
                "essay_id": essay_id,
                "feedback": {
                    "corrected_text": "Children should start school early.",
                    "model_text": "Children benefit from starting school early.",
                    "scores": {
                        "task_response": band,
                        "coherence_cohesion": band,
                        "lexical_resource": band,
                        "grammatical_range_accuracy": band,
                    },
                },
            },
        )

    assert not result.is_error
    assert backend.essays[essay_id]["feedback"]["overall_band"] == 6.0
    for name in (
        "show_syllabus",
        "next_lessons_to_write",
        "show_lesson",
        "write_lesson",
        "add_lesson",
        "update_lesson",
        "move_lesson",
        "delete_lesson",
        "add_lesson_note",
        "add_exercises",
        "show_exercises",
        "update_exercise",
        "delete_exercise",
        "show_weak_points",
        "show_today_menu",
        "show_ielts_topics",
        "add_topic_words",
        "save_weekly_review",
        "show_weekly_reviews",
        "add_writing_prompts",
        "list_writing_prompts",
        "list_essays",
        "show_essay",
        "grade_essay",
    ):
        assert name in tools, name
    grading = tools["grade_essay"].description or ""
    assert "250" in grading and "Task Response" in grading and "General Training" in grading
    lesson = tools["write_lesson"].description or ""
    assert "日本人が間違えやすい点" in lesson and "よくある失敗" in lesson
    assert "あなた専用" in (tools["add_lesson"].description or "")
    assert "lesson_id" in grading
    today = tools["show_today_menu"].description or ""
    assert "今日の授業を用意して" in today and "show_weak_points" in today
    assert "コロケーション" in (tools["add_topic_words"].description or "")
    exercises = tools["add_exercises"].description or ""
    assert "answers" in exercises and "origin" in exercises
    prompts = tools["add_writing_prompts"].description or ""
    assert "To what extent do you agree or disagree?" in prompts
