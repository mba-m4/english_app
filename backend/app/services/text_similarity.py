import re
import unicodedata

_KATAKANA_START, _KATAKANA_END = ord("ァ"), ord("ヶ")
_KANA_OFFSET = ord("ァ") - ord("ぁ")
_IGNORED = str.maketrans("", "", "ー〜~")


def normalize_kana(text: str) -> str:
    """NFKC, katakana -> hiragana, and drop long-vowel marks so spelling variants align."""
    text = unicodedata.normalize("NFKC", text)
    text = "".join(
        chr(ord(c) - _KANA_OFFSET) if _KATAKANA_START <= ord(c) <= _KATAKANA_END else c
        for c in text
    )
    return text.translate(_IGNORED)


def _letters(text: str) -> list[str]:
    return [c for c in normalize_kana(text) if unicodedata.category(c)[0] in "LN"]


def _is_kanji(c: str) -> bool:
    return "\u4e00" <= c <= "\u9fff"


def is_kana_only(text: str) -> bool:
    """True when the text has kana and nothing else but punctuation and spaces."""
    letters = _letters(text)
    return bool(letters) and all("ぁ" <= c <= "ゖ" for c in letters)


def is_kana_heavy(text: str) -> bool:
    """True when fewer than half of the text's letters are kanji (kana-only included)."""
    letters = _letters(text)
    return 2 * sum(map(_is_kanji, letters)) < len(letters)


def _bigrams(text: str) -> set[str]:
    return {text[i : i + 2] for i in range(len(text) - 1)} or {text}


def bigram_dice(a: str, b: str) -> float:
    """Dice coefficient over character bigrams of the kana-normalized texts (0..1)."""
    x, y = _bigrams(normalize_kana(a)), _bigrams(normalize_kana(b))
    return 2 * len(x & y) / (len(x) + len(y))


def same_text_key(text: str) -> str:
    """Key under which two texts count as the same phrase: NFKC with all whitespace removed."""
    return "".join(unicodedata.normalize("NFKC", text).split())


_JAPANESE = re.compile(r"[぀-ヿ㐀-鿿ｦ-ﾟ]")


def contains_japanese(text: str) -> bool:
    """True if the text has any kana or kanji (so it is not an English input)."""
    return _JAPANESE.search(text) is not None
