"""One set of Japanese part-of-speech labels for every word in the word book."""

import re

PARTS_OF_SPEECH = (
    "名詞",
    "動詞",
    "形容詞",
    "副詞",
    "代名詞",
    "前置詞",
    "接続詞",
    "助動詞",
    "冠詞",
    "限定詞",
    "数詞",
    "間投詞",
    "句動詞",
    "熟語",
)

# Checked in order: "phrasal verb", "modal verb" and "adverb" before "verb".
_RULES: tuple[tuple[str, str], ...] = (
    (r"phrasal verb|句動詞", "句動詞"),
    (r"phrase|idiom|expression|熟語|句|成句|慣用", "熟語"),
    (r"modal|auxiliary|助動詞", "助動詞"),
    (r"pronoun|代名詞", "代名詞"),
    (r"adverb|副詞", "副詞"),
    (r"verb|動詞", "動詞"),
    (r"adjective|形容詞", "形容詞"),
    (r"preposition|前置詞", "前置詞"),
    (r"conjunction|接続詞", "接続詞"),
    (r"article|冠詞", "冠詞"),
    (r"determiner|限定詞", "限定詞"),
    (r"number|numeral|数詞", "数詞"),
    (r"interjection|exclamation|間投詞|感動詞", "間投詞"),
    (r"noun|名詞", "名詞"),
)


def to_japanese(label: str | None) -> str | None:
    """The Japanese label for a part of speech written any way (noun, 名詞, transitive verb,
    phrasal verb (intransitive)); a label it doesn't know is kept as written."""
    text = (label or "").strip()
    if not text:
        return None
    if text in PARTS_OF_SPEECH:
        return text
    lowered = text.lower()
    for pattern, japanese in _RULES:
        if re.search(pattern, lowered):
            return japanese
    return text
