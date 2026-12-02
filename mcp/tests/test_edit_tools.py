import pytest
from mcp.server.mcpserver.exceptions import ToolError

from english_app_mcp.tools import (
    delete_example,
    delete_meaning,
    delete_word,
    show_word,
    update_example,
    update_meaning,
    update_word,
)
from tests.fake_backend import FakeBackend


@pytest.fixture
def backend() -> FakeBackend:
    return FakeBackend()


async def test_show_word_numbers_the_meanings_and_examples_to_edit(backend: FakeBackend) -> None:
    vocab_id = backend.add(
        "annoying", "うっとうしい", part_of_speech="形容詞", sentence="So annoying."
    )

    text = await show_word(backend.api(), vocab_id)

    assert "annoying（単語）" in text
    assert "意味#1: うっとうしい（形容詞）" in text
    assert "例文#1: So annoying." in text


async def test_update_word_fixes_the_spelling(backend: FakeBackend) -> None:
    vocab_id = backend.add("grabb", "さっと取る")

    text = await update_word(backend.api(), vocab_id, headword="grab", cefr="B1")

    assert "直しました" in text and "grab" in text and "B1" in text


async def test_update_word_says_when_the_word_already_exists(backend: FakeBackend) -> None:
    backend.add("grab", "さっと取る")
    typo = backend.add("grabb", "つかむ")

    with pytest.raises(ToolError, match="同じ単語がすでに登録されています"):
        await update_word(backend.api(), typo, headword="Grab")


async def test_update_word_needs_something_to_change(backend: FakeBackend) -> None:
    vocab_id = backend.add("grab", "さっと取る")

    with pytest.raises(ToolError, match="変更する項目"):
        await update_word(backend.api(), vocab_id)


async def test_a_meaning_is_corrected_or_removed(backend: FakeBackend) -> None:
    vocab_id = backend.add("annoying", "うっとうしい", part_of_speech="形容詞")
    backend.items[vocab_id]["meanings"].append(
        {"id": 2, "meaning_ja": "面倒なこと", "part_of_speech": "名詞"}
    )

    fixed = await update_meaning(backend.api(), vocab_id, 1, meaning_ja="イライラさせる")
    assert "イライラさせる" in fixed

    removed = await delete_meaning(backend.api(), vocab_id, 2)
    assert "削除しました" in removed and "面倒なこと" not in removed

    with pytest.raises(ToolError, match="最後の意味は消せません"):
        await delete_meaning(backend.api(), vocab_id, 1)


async def test_an_example_is_removed(backend: FakeBackend) -> None:
    vocab_id = backend.add("grab", "さっと取る", sentence="Wrong sentence.")

    text = await delete_example(backend.api(), vocab_id, 1)

    assert "削除しました" in text
    assert backend.items[vocab_id]["contexts"] == []


async def test_a_word_is_deleted(backend: FakeBackend) -> None:
    vocab_id = backend.add("grabb", "さっと取る")

    text = await delete_word(backend.api(), vocab_id)

    assert "grabb" in text and "削除しました" in text
    assert vocab_id not in backend.items


async def test_an_example_translation_is_corrected_in_place(backend: FakeBackend) -> None:
    vocab_id = backend.add("grab", "さっと取る", sentence="I'll grab lunch.")

    text = await update_example(
        backend.api(), vocab_id, 1, japanese_translation="昼ごはん買ってくる。"
    )

    assert "例文を直しました" in text
    assert "例文#1: I'll grab lunch. — 昼ごはん買ってくる。" in text


async def test_update_example_needs_something_to_change(backend: FakeBackend) -> None:
    vocab_id = backend.add("grab", "さっと取る", sentence="I'll grab lunch.")

    with pytest.raises(ToolError, match="変更する項目"):
        await update_example(backend.api(), vocab_id, 1)
