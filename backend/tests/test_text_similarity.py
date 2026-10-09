import pytest

from app.services.text_similarity import bigram_dice, normalize_kana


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
