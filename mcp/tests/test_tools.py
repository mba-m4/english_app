import pytest
from mcp.server.mcpserver.exceptions import ToolError

from english_app_mcp.tools import WordInput, register_word, register_words, search_words
from tests.fake_backend import FakeBackend


def tired(**overrides: str | None) -> WordInput:
    fields: dict[str, str | None] = {
        "headword": "tired",
        "meaning_ja": "疲れた",
        "kind": "word",
        "part_of_speech": "形容詞",
        "cefr": "A2",
        "example_sentence": "I'm so tired today.",
        "example_translation": "今日はすごく疲れた。",
    }
    return WordInput.model_validate(fields | overrides)


@pytest.fixture
def backend() -> FakeBackend:
    return FakeBackend()


class TestRegisterWord:
    async def test_new_word_is_registered_with_its_sentence(self, backend: FakeBackend) -> None:
        text = await register_word(backend.api(), tired())

        assert backend.posts == [
            {
                "kind": "word",
                "headword": "tired",
                "meaning_ja": "疲れた",
                "part_of_speech": "形容詞",
                "cefr": "A2",
                "example_sentence": "I'm so tired today.",
                "example_translation": "今日はすごく疲れた。",
            }
        ]
        assert "新規登録" in text
        assert "tired" in text
        assert "疲れた（形容詞）" in text
        assert "A2" in text
        assert "未学習" in text
        assert "id: 1" in text
        assert "I'm so tired today." in text

    async def test_known_word_reports_the_added_meaning(self, backend: FakeBackend) -> None:
        backend.add("tired", "疲れた", part_of_speech="形容詞", cefr="A2", recall_state="learning")

        text = await register_word(
            backend.api(), tired(meaning_ja="うんざりした", example_sentence=None)
        )

        assert "既存の単語" in text
        assert "意味を追加" in text
        assert "新規登録" not in text
        assert "疲れた（形容詞）" in text and "うんざりした（形容詞）" in text
        assert "覚えかけ" in text

    async def test_known_word_reports_the_added_sentence(self, backend: FakeBackend) -> None:
        backend.add("tired", "疲れた", cefr="A2")

        text = await register_word(backend.api(), tired())

        assert "既存の単語に例文を追加" in text
        assert "意味を追加" not in text

    async def test_known_word_with_nothing_new_says_so(self, backend: FakeBackend) -> None:
        backend.add("tired", "疲れた", cefr="A2", sentence="I'm so tired today.")

        text = await register_word(backend.api(), tired())

        assert "登録済み" in text
        assert "追加" not in text.splitlines()[0]

    async def test_a_known_proper_noun_is_found_in_other_capitals(
        self, backend: FakeBackend
    ) -> None:
        backend.add("Rhodes Scholar", "ローズ奨学生", kind="idiom", cefr="C1")

        text = await register_word(
            backend.api(),
            tired(
                headword="rhodes scholar",
                kind="idiom",
                meaning_ja="ローズ奨学生",
                example_sentence=None,
            ),
        )

        assert "新規登録" not in text
        assert "Rhodes Scholar" in text

    async def test_missing_cefr_shows_as_undetermined(self, backend: FakeBackend) -> None:
        text = await register_word(backend.api(), tired(cefr=None))
        assert "CEFR: 未判定" in text

    async def test_idiom_is_labelled_as_idiom(self, backend: FakeBackend) -> None:
        text = await register_word(
            backend.api(),
            tired(headword="give up", meaning_ja="諦める", kind="idiom", part_of_speech="句動詞"),
        )
        assert "give up（熟語）" in text

    async def test_backend_down_raises_a_japanese_tool_error(self, backend: FakeBackend) -> None:
        backend.down = True

        with pytest.raises(ToolError) as exc:
            await register_word(backend.api(), tired())
        assert "英単語アプリのサーバー" in str(exc.value)
        assert "Docker" in str(exc.value)

    async def test_backend_error_raises_a_tool_error(self, backend: FakeBackend) -> None:
        backend.rejects.add("tired")

        with pytest.raises(ToolError) as exc:
            await register_word(backend.api(), tired())
        assert "リクエストの形式が正しくありません" in str(exc.value)


class TestRegisterWords:
    async def test_one_line_per_word(self, backend: FakeBackend) -> None:
        backend.add("tired", "疲れた", cefr="A2")
        words = [tired(), tired(headword="exhausted", meaning_ja="疲れ果てた", cefr="B1")]

        text = await register_words(backend.api(), words)

        lines = [line for line in text.splitlines() if line.startswith("・")]
        assert len(lines) == 2
        assert "tired" in lines[0] and "例文を追加" in lines[0]
        assert "exhausted" in lines[1] and "新規登録" in lines[1] and "B1" in lines[1]

    async def test_keeps_going_after_a_failure(self, backend: FakeBackend) -> None:
        backend.rejects.add("tired")
        words = [tired(), tired(headword="exhausted", meaning_ja="疲れ果てた")]

        text = await register_words(backend.api(), words)

        assert "exhausted" in backend.posts[-1]["headword"]
        assert "1件失敗" in text
        failed = next(line for line in text.splitlines() if "tired" in line)
        assert "失敗" in failed and "リクエストの形式が正しくありません" in failed

    async def test_backend_down_stops_with_one_message(self, backend: FakeBackend) -> None:
        backend.down = True

        with pytest.raises(ToolError) as exc:
            await register_words(backend.api(), [tired(), tired(headword="exhausted")])
        assert str(exc.value).count("接続できません") == 1

    async def test_empty_list_is_rejected(self, backend: FakeBackend) -> None:
        with pytest.raises(ToolError):
            await register_words(backend.api(), [])


class TestSearchWords:
    async def test_lists_matches_with_meanings_level_and_state(self, backend: FakeBackend) -> None:
        backend.add(
            "tired", "疲れた", part_of_speech="形容詞", cefr="A2", recall_state="remembered"
        )
        backend.add("tiredness", "疲労", cefr=None)

        text = await search_words(backend.api(), "tired")

        assert "2件" in text
        tired_line = next(line for line in text.splitlines() if "tired（" in line)
        assert "疲れた" in tired_line and "A2" in tired_line and "覚えた" in tired_line
        assert "未判定" in text

    async def test_exact_headword_comes_first(self, backend: FakeBackend) -> None:
        backend.add("go", "行く")
        backend.add("good", "よい")
        backend.add("hangover", "二日酔い")

        text = await search_words(backend.api(), "Go")

        assert text.splitlines()[1].startswith("・go（")

    async def test_finds_by_japanese_meaning(self, backend: FakeBackend) -> None:
        backend.add("tired", "疲れた")
        text = await search_words(backend.api(), "疲れ")
        assert "tired" in text

    async def test_no_match_says_not_registered(self, backend: FakeBackend) -> None:
        text = await search_words(backend.api(), "serendipity")
        assert "登録されていません" in text

    async def test_backend_down_raises_a_tool_error(self, backend: FakeBackend) -> None:
        backend.down = True
        with pytest.raises(ToolError):
            await search_words(backend.api(), "tired")
