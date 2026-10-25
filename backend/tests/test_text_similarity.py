import pytest

from app.services.text_similarity import (
    bigram_dice,
    is_kana_heavy,
    is_kana_only,
    normalize_kana,
)


def test_normalize_kana_unifies_katakana_width_and_long_vowels() -> None:
    assert normalize_kana("イライラする") == "いらいらする"
    assert normalize_kana("ｲﾗｲﾗ") == "いらいら"
    assert normalize_kana("疲れたー〜") == "疲れた"


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("疲れた", "疲れたー"),
        ("イライラする", "いらいらする"),
        ("あいつマジむかつくんだよねー", "あいつマジでむかつく"),
        ("めっちゃ眠い", "めちゃくちゃ眠い"),
        ("ありがとね", "ありがとう"),
    ],
)
def test_spelling_variants_overlap(a: str, b: str) -> None:
    assert bigram_dice(a, b) >= 0.3


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("おなかすいた", "イライラする"),
        ("おなかすいた", "あいつむかつく"),
        ("ありがとね", "ねむい"),
    ],
)
def test_unrelated_hiragana_phrases_do_not_overlap(a: str, b: str) -> None:
    assert bigram_dice(a, b) < 0.3


def test_identical_single_character_texts_match() -> None:
    assert bigram_dice("愛", "愛") == 1.0


@pytest.mark.parametrize(
    "text", ["おなかすいた", "イライラする", "ｲﾗｲﾗ", "もうヘトヘト！", "ねむいー"]
)
def test_kana_only_texts(text: str) -> None:
    assert is_kana_only(text)


@pytest.mark.parametrize("text", ["疲れた", "ちょっと待って", "OKです", "", "ー！"])
def test_texts_with_other_characters_or_no_kana_are_not_kana_only(text: str) -> None:
    assert not is_kana_only(text)


@pytest.mark.parametrize(
    "text", ["疲れた", "面倒くさい", "ちょっと待って", "電車が遅れてる", "ねむい"]
)
def test_kana_heavy_texts_have_fewer_kanji_than_other_letters(text: str) -> None:
    assert is_kana_heavy(text)


@pytest.mark.parametrize("text", ["眠い", "電車遅延", "明日雨らしい", "今日は雨", "", "！"])
def test_texts_at_least_half_kanji_are_not_kana_heavy(text: str) -> None:
    assert not is_kana_heavy(text)


def test_contains_japanese() -> None:
    from app.services.text_similarity import contains_japanese

    assert contains_japanese("疲れた")
    assert contains_japanese("ちょっと待って")
    assert contains_japanese("OKです")
    assert not contains_japanese("I'm exhausted.")
    assert not contains_japanese("Ｈｅｌｌｏ")
