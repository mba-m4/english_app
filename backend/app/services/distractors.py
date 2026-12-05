"""Wrong choices that cannot be ruled out at a glance.

Random words from the whole book are easy to dismiss: an idiom among single words,
a noun where an adjective belongs, a long meaning among short ones. Each candidate
is scored on how much it resembles the right answer, and the wrong choices are
drawn from the best-scoring ones, at random among near-equals for variety.
"""

import random
from dataclasses import dataclass
from difflib import SequenceMatcher

from app.models.vocab import CEFR_LEVELS

# A candidate this far below the last of the best ones is not offered.
_MARGIN = 1.0
_OTHER_KIND = -10.0
_SAME_PART_OF_SPEECH = 3.0
_PER_CEFR_STEP = -0.5
_UNKNOWN_CEFR_STEPS = 2
_LENGTH = 2.0
_SPELLING = 4.0


@dataclass(frozen=True)
class Option:
    """A text that can be offered as a choice, with what it says about its word."""

    text: str
    kind: str
    parts_of_speech: frozenset[str]
    cefr: str | None


def _cefr_steps(a: str | None, b: str | None) -> int:
    if a is None or b is None:
        return _UNKNOWN_CEFR_STEPS
    return abs(CEFR_LEVELS.index(a) - CEFR_LEVELS.index(b))


def _score(answer: Option, other: Option, english: bool) -> float:
    score = 0.0 if other.kind == answer.kind else _OTHER_KIND
    if answer.parts_of_speech & other.parts_of_speech:
        score += _SAME_PART_OF_SPEECH
    score += _PER_CEFR_STEP * _cefr_steps(answer.cefr, other.cefr)
    lengths = sorted((len(answer.text), len(other.text)))
    score += _LENGTH * lengths[0] / max(lengths[1], 1)
    if english:
        score += _SPELLING * SequenceMatcher(None, answer.text.lower(), other.text.lower()).ratio()
    return score


def pick_distractors(
    answer: Option, pool: list[Option], count: int, rng: random.Random, *, english: bool
) -> list[str]:
    """Up to `count` texts from `pool` that look most like `answer`."""
    seen = {answer.text}
    unique = []
    for option in pool:
        if option.text not in seen:
            seen.add(option.text)
            unique.append(option)
    scored = sorted(((_score(answer, o, english), o.text) for o in unique), reverse=True)
    if len(scored) <= count:
        return [text for _, text in scored]
    floor = scored[count - 1][0] - _MARGIN
    close = [text for score, text in scored if score >= floor]
    return rng.sample(close, count)
