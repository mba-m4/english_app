"""Choosing wrong choices that look like the right one."""

import random

from app.services.distractors import Option, pick_distractors


def _word(text: str, pos: str = "名詞", cefr: str | None = "B1", kind: str = "word") -> Option:
    return Option(text=text, kind=kind, parts_of_speech=frozenset({pos}), cefr=cefr)


def _pick(answer: Option, pool: list[Option], english: bool = True) -> list[str]:
    return pick_distractors(answer, pool, 3, random.Random(0), english=english)


def test_an_idiom_is_offered_with_idioms_not_single_words() -> None:
    answer = _word("give up", "句動詞", kind="idiom")
    pool = [
        _word("apple"),
        _word("table"),
        _word("run"),
        _word("bread"),
        _word("put off", "句動詞", kind="idiom"),
        _word("look after", "句動詞", kind="idiom"),
        _word("take over", "句動詞", kind="idiom"),
    ]

    assert sorted(_pick(answer, pool)) == ["look after", "put off", "take over"]


def test_a_word_is_offered_with_words_of_the_same_part_of_speech() -> None:
    answer = _word("happy", "形容詞")
    pool = [
        _word("quickly", "副詞"),
        _word("table", "名詞"),
        _word("go", "動詞"),
        _word("sad", "形容詞"),
        _word("angry", "形容詞"),
        _word("tired", "形容詞"),
        _word("make up for", "熟語", kind="idiom"),
    ]

    assert sorted(_pick(answer, pool)) == ["angry", "sad", "tired"]


def test_english_choices_look_alike() -> None:
    answer = _word("affect", "動詞")
    pool = [_word(w, "動詞") for w in ("effect", "infect", "reflect", "eat", "go", "be", "do")]

    assert set(_pick(answer, pool)) == {"effect", "infect", "reflect"}


def test_a_long_meaning_is_offered_with_long_meanings() -> None:
    answer = _word("（期待などに）応える、満たす", "動詞")
    pool = [
        _word("行く", "動詞"),
        _word("見る", "動詞"),
        _word("食べる", "動詞"),
        _word("（予定などを）先に延ばす、延期する", "動詞"),
        _word("（責任などを）引き受ける、担う", "動詞"),
        _word("（問題などに）取り組む、対処する", "動詞"),
    ]

    assert len(set(_pick(answer, pool, english=False)) & {"行く", "見る", "食べる"}) == 0


def test_close_levels_win_when_all_else_is_equal() -> None:
    answer = _word("sun", cefr="A1")
    pool = [_word(w, cefr=c) for w, c in (("cat", "A1"), ("dog", "A2"), ("fun", "A1"))] + [
        _word(w, cefr="C2") for w in ("aaa", "bbb", "ccc")
    ]

    assert set(_pick(answer, pool)) == {"cat", "dog", "fun"}


def test_never_the_answer_twice_or_a_duplicate_and_fewer_when_few() -> None:
    answer = _word("sun")
    pool = [_word("sun"), _word("moon"), _word("moon")]

    assert _pick(answer, pool) == ["moon"]


def test_different_choices_come_up_on_different_days() -> None:
    answer = _word("sad", "形容詞")
    pool = [_word(f"word{i}", "形容詞") for i in range(10)]

    picks = {
        tuple(sorted(pick_distractors(answer, pool, 3, random.Random(s), english=False)))
        for s in range(10)
    }

    assert len(picks) > 1
