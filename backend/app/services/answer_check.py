import re
import unicodedata

_QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"'})
_PUNCTUATION = re.compile(r"[.,!?;:\"]")


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(_QUOTES).lower()
    return " ".join(_PUNCTUATION.sub(" ", text).split())


def answers_match(typed: str, expected: str) -> bool:
    """Typed answers ignore case, spacing, sentence punctuation and curly quotes."""
    normalized = _normalize(typed)
    return bool(normalized) and normalized == _normalize(expected)
