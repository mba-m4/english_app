"""Blank a word or idiom out of a sentence for fill-in-the-blank questions.

The written form wins when a sentence has it. Otherwise the sentence is read word by
word and a word matches in any inflected form (keys, wore, stolen), so the AI's
example sentences can be used although they rarely use the dictionary form.

Idioms are written with placeholders ("get on someone's nerves", "feel like doing");
the words standing in for them stay visible, as do contractions ("It's _____ rain."),
and a particle may be split off by an object ("throwing that away").
"""

import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import NamedTuple

import simplemma

from app.services.answer_check import phrase_core, straighten_quotes

CLOZE_BLANK = "_____"
# A word the sentence keeps between two blanks, as shown in a choice.
GAP = "___"

_TOKEN = re.compile(r"[A-Za-z]+(?=n't\b)|n't\b|'[A-Za-z]+|[A-Za-z]+(?:-[A-Za-z]+)*")
_CONTRACTIONS = {
    "'m": {"be"},
    "'re": {"be"},
    "'s": {"be", "have"},
    "'ve": {"have"},
    "'ll": {"will"},
    "'d": {"would", "have"},
    "n't": {"not"},
}
_OBJECTS = {"someone", "somebody", "sb", "something", "sth"}
_POSSESSIVES = {"someone's", "somebody's", "one's", "sb's"}
_POSSESSIVE_WORDS = {"my", "your", "his", "her", "its", "our", "their", "whose"}
_REFLEXIVES = {"oneself", "yourself", "myself", "himself", "herself", "itself"}
_REFLEXIVE_WORDS = _REFLEXIVES | {"ourselves", "yourselves", "themselves"}
_ARTICLES = {"a", "an", "the"}
_PARTICLES = {"away", "out", "up", "off", "back", "down", "in", "on", "over", "around"}
# Words an adverb, "not" or a subject may come between: "I'm really into", "Isn't that
# supposed to", "throwing that away".
_MAX_GAP = 2


@dataclass(frozen=True)
class _Token:
    start: int
    end: int
    forms: frozenset[str]
    contraction: bool


def _stems(word: str) -> set[str]:
    """Base forms simplemma misses (craving, mixing): undo -ing/-ed/-s by hand."""
    stems = set()
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            stem = word[: -len(suffix)]
            stems |= {stem, stem + "e"}
            if len(stem) >= 4 and stem[-1] == stem[-2]:
                stems.add(stem[:-1])  # planning → plan
    if word.endswith("ies") and len(word) > 4:
        stems.add(word[:-3] + "y")
    return stems


def _tokens(sentence: str) -> list[_Token]:
    tokens = []
    for m in _TOKEN.finditer(sentence):
        text = m.group().lower()
        if text in _CONTRACTIONS or text.startswith("'"):
            forms = _CONTRACTIONS.get(text, set())
            tokens.append(_Token(m.start(), m.end(), frozenset(forms), contraction=True))
        else:
            lemma = simplemma.lemmatize(text, lang="en").lower()
            forms = {text, lemma} | _stems(text)
            tokens.append(_Token(m.start(), m.end(), frozenset(forms), contraction=False))
    return tokens


@dataclass(frozen=True)
class _Part:
    """One word of the headword: which sentence words it takes and whether to blank them."""

    accepts: Callable[[list[_Token]], bool]
    sizes: range
    blank: bool = False
    gap_after: int = 0


def _words(test: Callable[[_Token], bool]) -> Callable[[list[_Token]], bool]:
    return lambda tokens: all(not t.contraction and test(t) for t in tokens)


def _possessive(tokens: list[_Token]) -> bool:
    if len(tokens) == 1:
        return not tokens[0].contraction and bool(tokens[0].forms & _POSSESSIVE_WORDS)
    return not tokens[0].contraction and tokens[1].forms == _CONTRACTIONS["'s"]


def _ing(token: _Token) -> bool:
    return any(f.endswith("ing") for f in token.forms)


def _part(word: str, idiom: bool) -> _Part:
    lower = word.lower()
    if word in ("~", "A", "B"):
        return _Part(_words(lambda _: True), range(1, 7))
    if lower in ("doing", "~ing"):
        return _Part(_words(_ing), range(1, 2))
    if lower in _OBJECTS:
        return _Part(_words(lambda _: True), range(1, 5))
    if lower in _POSSESSIVES:
        return _Part(_possessive, range(1, 3))
    if lower in _REFLEXIVES:
        return _Part(_words(lambda t: bool(t.forms & _REFLEXIVE_WORDS)), range(1, 2))
    if idiom and lower in _ARTICLES:
        return _Part(
            _words(lambda t: bool(t.forms & _ARTICLES)), range(1, -1, -1), True, gap_after=1
        )
    if idiom and lower == "be":
        return _Part(lambda ts: "be" in ts[0].forms, range(1, 2), gap_after=_MAX_GAP)
    return _Part(lambda ts: lower in ts[0].forms, range(1, 2), blank=True)


def _words_of(headword: str) -> list[str]:
    return re.sub(r"\([^)]*\)", " ", straighten_quotes(headword)).strip().rstrip(".!?").split()


def _parts(headword: str) -> list[_Part]:
    words = _words_of(headword)
    parts = [_part(w, idiom=len(words) > 1) for w in words]
    # An object may split a phrasal verb from its particle.
    return [
        _Part(p.accepts, p.sizes, p.blank, _MAX_GAP)
        if i + 1 < len(words) and words[i + 1].lower() in _PARTICLES
        else p
        for i, p in enumerate(parts)
    ]


# How a headword lines up with a sentence: (token index, blanked?, headword word index)
# triples; words the idiom lets in between have no headword word (-1).
_Match = list[tuple[int, bool, int]]


def _matches_at(
    parts: list[_Part], tokens: list[_Token], at: int, word: int = 0
) -> Iterator[_Match]:
    if word == len(parts):
        yield []
        return
    part = parts[word]
    rest = word + 1 < len(parts)
    for size in part.sizes:
        taken = tokens[at : at + size]
        if len(taken) < size or (size and not part.accepts(taken)):
            continue
        took = [(at + i, part.blank and not t.contraction, word) for i, t in enumerate(taken)]
        after = at + size
        for gap in range(min(part.gap_after if rest else 0, len(tokens) - after) + 1):
            for tail in _matches_at(parts, tokens, after + gap, word + 1):
                yield [*took, *[(after + i, False, -1) for i in range(gap)], *tail]


def _blank_tokens(sentence: str, headword: str) -> tuple[str, str] | None:
    tokens = _tokens(sentence)
    words = _words_of(headword)
    parts = _parts(headword)
    for at in range(len(tokens)):
        for match in _matches_at(parts, tokens, at):
            blanked = [(i, w) for i, blank, w in match if blank]
            if blanked:
                runs = _runs([i for i, _ in blanked])
                return _replace(sentence, tokens, runs), _shape(headword, words, blanked, runs)
    return None


def _runs(indexes: list[int]) -> list[list[int]]:
    """Neighbouring blanked words, which become one blank."""
    runs: list[list[int]] = []
    for i in indexes:
        if runs and runs[-1][-1] == i - 1:
            runs[-1].append(i)
        else:
            runs.append([i])
    return runs


def _shape(
    headword: str, words: list[str], blanked: list[tuple[int, int]], runs: list[list[int]]
) -> str:
    """The headword with a gap wherever the sentence keeps a word between two blanks."""
    if len(runs) == 1:
        return headword
    word_of = dict(blanked)
    groups = []
    for run in runs:
        seen: list[int] = []
        for i in run:
            if word_of[i] not in seen:
                seen.append(word_of[i])
        groups.append(" ".join(words[w] for w in seen))
    return f" {GAP} ".join(groups)


def _replace(sentence: str, tokens: list[_Token], runs: list[list[int]]) -> str:
    out, pos = [], 0
    for run in runs:
        out += [sentence[pos : tokens[run[0]].start], CLOZE_BLANK]
        pos = tokens[run[-1]].end
    return "".join([*out, sentence[pos:]])


def _blank_as_written(sentence: str, headword: str) -> str | None:
    core = phrase_core(headword)
    if not core:
        return None
    pattern = re.compile(rf"(?<!\w){re.escape(core)}(?!\w)", re.IGNORECASE)
    blanked, found = pattern.subn(CLOZE_BLANK, sentence, count=1)
    return blanked if found else None


class Cloze(NamedTuple):
    sentence: str
    translation: str
    # The headword as the choice to show: with a gap per word the sentence keeps
    # between blanks ("throw ___ away"), else as it is.
    answer: str

    @property
    def gaps(self) -> int:
        return self.answer.split().count(GAP)


def cloze_of(headword: str, phrases: list[tuple[str, str]]) -> Cloze | None:
    """The first phrase with the word blanked out, and the phrase's Japanese."""
    for sentence, translation in phrases:
        blanked = _blank_as_written(straighten_quotes(sentence), headword)
        if blanked is not None:
            return Cloze(blanked, translation, headword)
    for sentence, translation in phrases:
        found = _blank_tokens(straighten_quotes(sentence), headword)
        if found is not None:
            return Cloze(found[0], translation, found[1])
    return None


_STAND_INS = _OBJECTS | _POSSESSIVES | _REFLEXIVES | {"~", "doing", "~ing"}


def _stand_in(word: str) -> bool:
    # "A" and "B" stand in for anything only in capitals: "a" is the article.
    return word in ("A", "B") or word.lower() in _STAND_INS


def shape_like(text: str, gaps: int) -> str | None:
    """Another choice with as many gaps: its placeholders (someone, one's) become the
    gaps, then words after its first ones do. None if it is too short."""
    if gaps == 0:
        return text
    words = text.split()
    shaped: list[str] = []
    left = gaps
    for word in words:
        if left and _stand_in(word) and shaped:
            shaped.append(GAP)
            left -= 1
        else:
            shaped.append(word)
    at = 1
    while left and at < len(shaped):
        if shaped[at] != GAP and shaped[at - 1] != GAP:
            shaped.insert(at, GAP)
            left -= 1
        at += 1
    if left or shaped[-1] == GAP:
        return None
    return " ".join(shaped)
