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


async def test_offers_exactly_the_three_word_book_tools(server: MCPServer) -> None:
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
