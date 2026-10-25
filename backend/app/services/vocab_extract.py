"""Split English phrases into the words to register in the word book.

`tokenize` expands contractions and drops punctuation and numbers; `extract_lemmas`
reduces each word to its dictionary form with simplemma. simplemma cannot tell a
participle adjective from a verb (tired → tire), so the AI's headwords for surface
forms in the phrase win when given.
"""

import re

import simplemma

_WORD = re.compile(r"[A-Za-z]+(?:[-'][A-Za-z]+)*")

# Contraction suffixes → full words. "'s" is dropped: possessive or "is" can't be told
# apart without parsing, and "be" is registered from other phrases anyway.
_SUFFIXES = {"'m": "am", "'re": "are", "'ve": "have", "'ll": "will", "'d": "would", "'s": None}
_NEGATIONS = {"can't": ["can", "not"], "won't": ["will", "not"], "shan't": ["shall", "not"]}
_SPECIAL = {"let's": ["let", "us"]}

# simplemma maps object/possessive pronouns to the subject form (us → we); learners
# look these up as written.
_KEEP_AS_WRITTEN = {"me", "us", "him", "her", "them", "my", "your", "our", "their", "his", "its"}


def _expand(word: str) -> list[str]:
    lower = word.lower()
    for table in (_SPECIAL, _NEGATIONS):
        if lower in table:
            parts = table[lower]
            # Keep the original capital on the first part ("Let's" → "Let").
            return [word[0] + parts[0][1:], *parts[1:]]
    if lower.endswith("n't"):
        return [word[:-3], "not"]
    for suffix, full in _SUFFIXES.items():
        if lower.endswith(suffix) and len(lower) > len(suffix):
            return [word[: -len(suffix)]] + ([full] if full else [])
    return [word]


def tokenize(text: str) -> list[str]:
    text = text.replace("’", "'").replace("‘", "'")
    parts = [part for word in _WORD.findall(text) for part in _expand(word)]
    # Stray letters such as the "p" and "m" of "p.m." are not words.
    return [p for p in parts if len(p) > 1 or p.lower() in ("a", "i")]


def _lemma(token: str) -> str:
    lower = token.lower()
    if lower == "i":
        return "I"
    if lower in _KEEP_AS_WRITTEN:
        return lower
    lemma: str = simplemma.lemmatize(lower, lang="en")
    return lemma.lower()


def extract_lemmas(text: str, headwords: dict[str, str] | None = None) -> list[str]:
    """Dictionary forms of every word in `text`, deduped in first-seen order.

    `headwords` maps a surface form in the text to the AI's headword for it.
    """
    overrides = {k.lower(): v for k, v in (headwords or {}).items()}
    lemmas: list[str] = []
    for token in tokenize(text):
        lemma = overrides.get(token.lower()) or _lemma(token)
        if lemma not in lemmas:
            lemmas.append(lemma)
    return lemmas
