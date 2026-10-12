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


def _bigrams(text: str) -> set[str]:
    return {text[i : i + 2] for i in range(len(text) - 1)} or {text}


def bigram_dice(a: str, b: str) -> float:
    """Dice coefficient over character bigrams of the kana-normalized texts (0..1)."""
    x, y = _bigrams(normalize_kana(a)), _bigrams(normalize_kana(b))
    return 2 * len(x & y) / (len(x) + len(y))


def same_text_key(text: str) -> str:
    """Key under which two texts count as the same phrase: NFKC with all whitespace removed."""
    return "".join(unicodedata.normalize("NFKC", text).split())
