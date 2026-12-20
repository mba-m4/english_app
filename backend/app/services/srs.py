"""Simplified SM-2 spaced repetition (design §11)."""

import math
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

MIN_EASE_FACTOR = 1.3
# SM-2's starting ease, which a word gets again when it is reset to new.
DEFAULT_EASE_FACTOR = 2.5
FAST_ANSWER_MS = 3000
SLOW_ANSWER_MS = 10000


@dataclass(frozen=True)
class SrsState:
    interval_days: int
    ease_factor: float
    repetitions: int


def quality_from(result: str, response_time_ms: int | None) -> int:
    """SM-2 quality (2–5) from the answer and how fast it came."""
    if result != "correct":
        return 2
    if response_time_ms is None:
        return 4
    if response_time_ms <= FAST_ANSWER_MS:
        return 5
    if response_time_ms > SLOW_ANSWER_MS:
        return 3
    return 4


SelfGrade = Literal["again", "hard", "good", "easy"]

_SELF_GRADE_QUALITY: dict[SelfGrade, int] = {"again": 2, "hard": 3, "good": 4, "easy": 5}


def quality_from_self_grade(grade: SelfGrade) -> int:
    """SM-2 quality for a flashcard the learner graded themselves (again = forgot)."""
    return _SELF_GRADE_QUALITY[grade]


def apply_review(state: SrsState, quality: int, today: date) -> tuple[SrsState, date]:
    """Return the next SRS state and its due date after one answer."""
    miss = 5 - quality
    ease = max(MIN_EASE_FACTOR, state.ease_factor + (0.1 - miss * (0.08 + miss * 0.02)))
    if quality < 3:
        interval, repetitions = 1, 0
    else:
        repetitions = state.repetitions + 1
        if repetitions == 1:
            interval = 1
        elif repetitions == 2:
            interval = 3
        else:
            # Round half up (Python's round() would turn 7.5 into 8 but 6.5 into 6).
            interval = math.floor(state.interval_days * state.ease_factor + 0.5)
    return SrsState(interval, ease, repetitions), today + timedelta(days=interval)


# The one learning state of a word, shown everywhere (study ranges, stats, the board,
# the progress charts). It follows the estimated recall, so it fades without review.
RecallState = Literal["new", "forgotten", "learning", "remembered"]

# Below this estimated recall a word counts as forgotten again.
LEARNING_RETENTION = 0.7
# Below this a remembered word slides back to learning: on the same curve, so a word
# with a long interval stays remembered a while after its due date (21 days: 12 more).
REMEMBERED_RETENTION = 0.85
REMEMBERED_INTERVAL_DAYS = 21


def retention(interval_days: int, days_since_review: int) -> float:
    """Estimated recall on a forgetting curve (FSRS power form) that is 90% at the interval."""
    stability = max(interval_days, 1)
    return 1 / (1 + max(days_since_review, 0) / (9 * stability))


def recall_state(
    repetitions: int, interval_days: int, days_since_review: int | None
) -> RecallState:
    """new: never answered; forgotten: last answer wrong or recall below 70%;
    remembered: a 21-day+ interval with recall at or above 85%; learning: everything between."""
    if days_since_review is None:
        return "new"
    if repetitions == 0 or retention(interval_days, days_since_review) < LEARNING_RETENTION:
        return "forgotten"
    if (
        interval_days >= REMEMBERED_INTERVAL_DAYS
        and retention(interval_days, days_since_review) >= REMEMBERED_RETENTION
    ):
        return "remembered"
    return "learning"
