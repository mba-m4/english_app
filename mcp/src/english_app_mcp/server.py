"""MCP server (stdio) that lets Claude Desktop add words to the english_app word book."""

import logging
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Annotated, Literal

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from pydantic import Field

from english_app_mcp import tools
from english_app_mcp.client import VocabApi, api_base_url
from english_app_mcp.tools import Cefr, WordInput

ApiFactory = Callable[[], AbstractAsyncContextManager[VocabApi]]

REQUEST_TIMEOUT_SECONDS = 15.0

INSTRUCTIONS = """\
ユーザーの英単語アプリ（個人用の単語帳）に、会話中に出てきた英単語・熟語を登録するためのツールです。
登録は、ユーザーが頼んだとき（「この単語登録して」など）か、提案に同意したときだけ行ってください。
登録済みか確かめたいときは search_words を使います。
間違えて登録したものは show_word で番号を確かめてから、update_word・update_meaning・
update_example・delete_meaning・delete_example で直します。単語ごと消す delete_word は、ユーザーが
はっきり「削除して」と言ったときだけ使います。"""

REGISTER_RULES = """\
- ユーザーが頼んだとき（「この単語登録して」「今の単語、単語帳に入れて」など）か、\
あなたの提案にユーザーが同意したときだけ登録してください。勝手に登録しないこと。
- headword は辞書形にする（went→go, dogs→dog）。ただし tired・interested・broken のような\
分詞形容詞は形容詞としてそのまま登録する。
- 固有名詞・略語は大文字を残す（Rhodes Scholar, ATAR, Dean's List）。それ以外は小文字で書く。
- 2語以上の熟語・句動詞・決まり文句（give up, look forward to, by the way など）は\
kind を "idiom" にする。
- a, the, I, be, and のような基本的な機能語は、ユーザーが明示的に頼まない限り登録しない。
- meaning_ja はこの会話での意味、cefr は A1〜C2 の見立て。
- part_of_speech は次のどれか1つで、その語に実際にある品詞を選ぶ: \
名詞, 動詞, 形容詞, 副詞, 代名詞, 前置詞, 接続詞, 助動詞, 冠詞, 限定詞, 数詞, 間投詞, 句動詞, 熟語
- example_sentence には、この会話でその単語が実際に出てきた英文をそのまま入れ、\
example_translation にその自然な日本語訳を入れる。\
アプリではこの文が単語の例文として表示されるので、作った文より会話中の実際の文を優先すること。
- すでに登録済みの単語は重複せず、違う意味や新しい例文だけが追加されます。"""

REGISTER_WORD_DESCRIPTION = f"""\
英単語・熟語を1つ、ユーザーの英単語アプリの単語帳に登録します。

{REGISTER_RULES}

結果として「新規登録」か「既存の単語に意味/例文を追加」か、意味・CEFR・学習状態・id を返します。\
結果はユーザーに短く伝えてください。"""

REGISTER_WORDS_DESCRIPTION = f"""\
複数の英単語・熟語をまとめて単語帳に登録します（各要素は register_word と同じ項目）。\
1つが失敗しても残りは登録し、1語につき1行で結果を返します。

{REGISTER_RULES}"""

SEARCH_WORDS_DESCRIPTION = """\
ユーザーの単語帳にすでに登録されている単語・熟語を探します。英語の見出し語か日本語の意味の\
一部で検索でき（部分一致）、見出し語・意味・CEFR・学習状態（未学習/覚えていない/覚えかけ/覚えた）を返します。\
「それはもう登録済みです」と伝えたり、登録前に重複を確かめたりするときに使います。"""


def _desc(field: str) -> str | None:
    return WordInput.model_fields[field].description


@asynccontextmanager
async def backend_api() -> AsyncIterator[VocabApi]:
    async with httpx.AsyncClient(base_url=api_base_url(), timeout=REQUEST_TIMEOUT_SECONDS) as http:
        yield VocabApi(http)


def build_server(make_api: ApiFactory = backend_api) -> MCPServer:
    server = MCPServer(name="english-app", instructions=INSTRUCTIONS)
    writes = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True)

    @server.tool(title="単語帳に登録", description=REGISTER_WORD_DESCRIPTION, annotations=writes)
    async def register_word(
        headword: Annotated[str, Field(min_length=1, description=_desc("headword"))],
        meaning_ja: Annotated[str, Field(min_length=1, description=_desc("meaning_ja"))],
        kind: Annotated[Literal["word", "idiom"], Field(description=_desc("kind"))] = "word",
        part_of_speech: Annotated[str | None, Field(description=_desc("part_of_speech"))] = None,
        cefr: Annotated[Cefr | None, Field(description=_desc("cefr"))] = None,
        example_sentence: Annotated[
            str | None, Field(description=_desc("example_sentence"))
        ] = None,
        example_translation: Annotated[
            str | None, Field(description=_desc("example_translation"))
        ] = None,
    ) -> str:
        word = WordInput(
            headword=headword,
            meaning_ja=meaning_ja,
            kind=kind,
            part_of_speech=part_of_speech,
            cefr=cefr,
            example_sentence=example_sentence,
            example_translation=example_translation,
        )
        async with make_api() as api:
            return await tools.register_word(api, word)

    @server.tool(
        title="単語帳にまとめて登録", description=REGISTER_WORDS_DESCRIPTION, annotations=writes
    )
    async def register_words(
        words: Annotated[list[WordInput], Field(min_length=1, description="登録する単語のリスト")],
    ) -> str:
        async with make_api() as api:
            return await tools.register_words(api, words)

    @server.tool(
        title="単語帳を検索",
        description=SEARCH_WORDS_DESCRIPTION,
        annotations=ToolAnnotations(read_only_hint=True),
    )
    async def search_words(
        query: Annotated[
            str,
            Field(min_length=1, max_length=200, description="英語の見出し語か日本語の意味の一部"),
        ],
    ) -> str:
        async with make_api() as api:
            return await tools.search_words(api, query)

    edits = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True)
    removes = ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=True)
    VocabId = Annotated[
        int, Field(description="単語の id（register_word・search_words の結果に出る）")
    ]

    @server.tool(
        title="単語の詳細",
        description=(
            "単語帳の単語1つの詳細を表示します。意味と例文に番号（意味#1、例文#2 など）が付くので、"
            "直したり消したりする前に必ずこれで番号を確かめてください。"
        ),
        annotations=ToolAnnotations(read_only_hint=True),
    )
    async def show_word(vocab_id: VocabId) -> str:
        async with make_api() as api:
            return await tools.show_word(api, vocab_id)

    @server.tool(
        title="単語を直す",
        description=(
            "間違えて登録した単語の見出し語のつづり・種類（word/idiom）・CEFR を直します。"
            "変えたい項目だけ指定します。直した先と同じ単語がもうある場合は直せないので、"
            "そのときはユーザーに伝えて、どちらかを消すか相談してください。"
        ),
        annotations=edits,
    )
    async def update_word(
        vocab_id: VocabId,
        headword: Annotated[str | None, Field(description="正しい見出し語（辞書形）")] = None,
        kind: Annotated[
            Literal["word", "idiom"] | None, Field(description="1語なら word、熟語なら idiom")
        ] = None,
        cefr: Annotated[Cefr | None, Field(description="正しい CEFR レベル")] = None,
    ) -> str:
        async with make_api() as api:
            return await tools.update_word(api, vocab_id, headword=headword, kind=kind, cefr=cefr)

    @server.tool(
        title="意味を直す",
        description="単語の意味の1つ（show_word の 意味#番号）の日本語訳や品詞を直します。",
        annotations=edits,
    )
    async def update_meaning(
        vocab_id: VocabId,
        meaning_id: Annotated[int, Field(description="show_word で見た 意味#番号 の番号")],
        meaning_ja: Annotated[str | None, Field(description="正しい日本語の意味")] = None,
        part_of_speech: Annotated[str | None, Field(description=_desc("part_of_speech"))] = None,
    ) -> str:
        async with make_api() as api:
            return await tools.update_meaning(
                api, vocab_id, meaning_id, meaning_ja=meaning_ja, part_of_speech=part_of_speech
            )

    @server.tool(
        title="意味を消す",
        description=(
            "間違った意味を1つ消します（show_word の 意味#番号）。最後の1つは消せないので、"
            "そのときは update_meaning で書き換えてください。"
        ),
        annotations=removes,
    )
    async def delete_meaning(
        vocab_id: VocabId,
        meaning_id: Annotated[int, Field(description="show_word で見た 意味#番号 の番号")],
    ) -> str:
        async with make_api() as api:
            return await tools.delete_meaning(api, vocab_id, meaning_id)

    @server.tool(
        title="例文を直す",
        description=(
            "例文（show_word の 例文#番号）の英文や和訳をその場で直します。"
            "消して登録し直す必要はありません。変えたい項目だけ指定します。"
        ),
        annotations=edits,
    )
    async def update_example(
        vocab_id: VocabId,
        example_id: Annotated[int, Field(description="show_word で見た 例文#番号 の番号")],
        english_sentence: Annotated[str | None, Field(description="正しい英文")] = None,
        japanese_translation: Annotated[str | None, Field(description="正しい和訳")] = None,
    ) -> str:
        async with make_api() as api:
            return await tools.update_example(
                api,
                vocab_id,
                example_id,
                english_sentence=english_sentence,
                japanese_translation=japanese_translation,
            )

    @server.tool(
        title="例文を消す",
        description="間違って付いた例文を1つ消します（show_word の 例文#番号）。",
        annotations=removes,
    )
    async def delete_example(
        vocab_id: VocabId,
        example_id: Annotated[int, Field(description="show_word で見た 例文#番号 の番号")],
    ) -> str:
        async with make_api() as api:
            return await tools.delete_example(api, vocab_id, example_id)

    @server.tool(
        title="単語を削除",
        description=(
            "単語を単語帳から削除します。意味・例文・学習の記録もすべて消え、元に戻せません。"
            "ユーザーがその単語の削除をはっきり頼んだときだけ使い、迷ったら先に確認してください。"
        ),
        annotations=removes,
    )
    async def delete_word(vocab_id: VocabId) -> str:
        async with make_api() as api:
            return await tools.delete_word(api, vocab_id)

    return server


def main() -> None:
    # httpx logs every request at INFO; keep Claude Desktop's server log readable.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    build_server().run("stdio")


if __name__ == "__main__":
    main()
