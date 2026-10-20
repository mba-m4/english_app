from datetime import date

import pytest

from app.services.srs import (
    SrsState,
    apply_review,
    board_column,
    mastery_status,
    quality_from,
    retention,
)

TODAY = date(2026, 10, 10)
NEW = SrsState(interval_days=0, ease_factor=2.5, repetitions=0)


@pytest.mark.parametrize(
    ("result", "response_time_ms", "expected"),
    [
        ("incorrect", 1000, 2),
        ("skip", None, 2),
        ("correct", 3000, 5),
        ("correct", 3001, 4),
        ("correct", 10000, 4),
        ("correct", 10001, 3),
        ("correct", None, 4),
    ],
)
def test_quality_from_result_and_speed(
    result: str, response_time_ms: int | None, expected: int
) -> None:
    assert quality_from(result, response_time_ms) == expected


def test_first_correct_answer_schedules_one_day() -> None:
    state, due = apply_review(NEW, 4, TODAY)

    assert state == SrsState(interval_days=1, ease_factor=2.5, repetitions=1)
    assert due == date(2026, 10, 11)


def test_second_correct_answer_schedules_three_days() -> None:
    state, due = apply_review(SrsState(1, 2.5, 1), 4, TODAY)

    assert (state.interval_days, state.repetitions) == (3, 2)
    assert due == date(2026, 10, 13)


def test_later_correct_answers_multiply_interval_by_ease_and_round_half_up() -> None:
    # 3 × 2.5 = 7.5 → 8
    state, _ = apply_review(SrsState(3, 2.5, 2), 4, TODAY)

    assert (state.interval_days, state.repetitions) == (8, 3)


def test_ease_factor_follows_sm2_formula() -> None:
    assert apply_review(NEW, 5, TODAY)[0].ease_factor == pytest.approx(2.6)
    assert apply_review(NEW, 4, TODAY)[0].ease_factor == pytest.approx(2.5)
    assert apply_review(NEW, 3, TODAY)[0].ease_factor == pytest.approx(2.36)
    assert apply_review(NEW, 2, TODAY)[0].ease_factor == pytest.approx(2.18)


def test_ease_factor_never_drops_below_1_3() -> None:
    state, _ = apply_review(SrsState(1, 1.4, 1), 2, TODAY)

    assert state.ease_factor == pytest.approx(1.3)


def test_incorrect_answer_resets_to_one_day() -> None:
    state, due = apply_review(SrsState(20, 2.5, 5), 2, TODAY)

    assert (state.interval_days, state.repetitions) == (1, 0)
    assert due == date(2026, 10, 11)


@pytest.mark.parametrize(
    ("repetitions", "interval_days", "expected"),
    [
        (0, 0, "new"),
        (0, 1, "weak"),  # answered wrong at least once: reset but no longer new
        (1, 1, "weak"),
        (2, 3, "learning"),
        (3, 6, "learning"),
        (3, 7, "almost"),
        (4, 20, "almost"),
        (5, 21, "mastered"),
    ],
)
def test_mastery_status(repetitions: int, interval_days: int, expected: str) -> None:
    assert mastery_status(repetitions, interval_days) == expected


def test_retention_is_full_right_after_a_review_and_90_percent_at_the_interval() -> None:
    assert retention(interval_days=10, days_since_review=0) == 1.0
    assert retention(interval_days=10, days_since_review=10) == pytest.approx(0.9)
    assert retention(interval_days=1, days_since_review=1) == pytest.approx(0.9)


def test_retention_fades_slower_for_longer_intervals() -> None:
    assert retention(interval_days=30, days_since_review=20) > retention(
        interval_days=3, days_since_review=20
    )


@pytest.mark.parametrize(
    ("repetitions", "interval_days", "days_since_review", "column"),
    [
        (None, 0, None, "not_yet"),  # never reviewed
        (0, 1, 0, "not_yet"),  # last answer was wrong
        (1, 1, 0, "learning"),
        (3, 7, 3, "learning"),
        (4, 21, 0, "remembered"),
        (4, 21, 21, "remembered"),  # still 90% recall at the interval
        (4, 21, 22, "learning"),  # overdue: slides left
        (4, 21, 90, "not_yet"),  # long forgotten: slides further left
        (1, 1, 4, "not_yet"),
    ],
)
def test_board_column_follows_the_forgetting_curve(
    repetitions: int | None, interval_days: int, days_since_review: int | None, column: str
) -> None:
    assert board_column(repetitions, interval_days, days_since_review) == column
