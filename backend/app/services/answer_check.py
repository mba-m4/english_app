import re
import unicodedata

_QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"'})
_PUNCTUATION = re.compile(r"[.,!?;:\"]")


def straighten_quotes(text: str) -> str:
    return text.translate(_QUOTES)


def phrase_core(text: str) -> str:
    """The expression without trailing sentence punctuation, as it appears mid-sentence."""
    return straighten_quotes(text).strip().rstrip(".!?,").rstrip()


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(_QUOTES).lower()
    return " ".join(_PUNCTUATION.sub(" ", text).split())


def answers_match(typed: str, expected: str) -> bool:
    """Typed answers ignore case, spacing, sentence punctuation and curly quotes."""
    normalized = _normalize(typed)
    return bool(normalized) and normalized == _normalize(expected)
