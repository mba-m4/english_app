"""Exercises for a lesson, written by Claude, checked here, and asked again until they stick."""

from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.usefixtures("fixed_today")

TODAY = date(2026, 10, 10)

EXERCISES: list[dict[str, Any]] = [
    {
        "kind": "choice",
        "prompt": "Everyone ___ here.",
        "choices": ["is", "are"],
        "answers": ["is"],
        "explanation": "everyone は単数扱い",
    },
    {
        "kind": "fill",
        "prompt": "The number of students ___ (be) rising.",
        "answers": ["is"],
        "explanation": "the number of は単数",
    },
    {
        "kind": "correct",
        "prompt": "There is many disadvantages.",
        "answers": ["There are many disadvantages."],
        "explanation": "disadvantages は複数",
        "origin": "12/18 の日記より",
    },
    {
        "kind": "reorder",
        "prompt": "「私のオフィスの人たちは親切だ」",
        "choices": ["The people", "in my office", "are", "kind"],
        "answers": ["The people in my office are kind."],
        "explanation": "主語は people",
    },
    {
        "kind": "transform",
        "prompt": "受動態に: They built this bridge in 1990.",
        "answers": ["This bridge was built in 1990.", "This bridge was built by them in 1990."],
        "explanation": "be + 過去分詞",
    },
]


def _lesson_id(client: TestClient, index: int = 2) -> int:
    syllabus = client.get("/api/curriculum/courses/grammar").json()
    return syllabus["chapters"][0]["lessons"][index]["id"]


def _add(client: TestClient, lesson_id: int) -> list[dict[str, Any]]:
    response = client.post(f"/api/curriculum/lessons/{lesson_id}/exercises", json=EXERCISES)
    assert response.status_code == 201
    return response.json()


def _answer(client: TestClient, exercise_id: int, answer: str) -> dict[str, Any]:
    response = client.post(
        f"/api/curriculum/exercises/{exercise_id}/attempts", json={"answer": answer}
    )
    assert response.status_code == 200
    return response.json()


def test_a_lesson_gets_exercises_of_every_kind(client: TestClient) -> None:
    lesson_id = _lesson_id(client)

    added = _add(client, lesson_id)

    listed = client.get(f"/api/curriculum/lessons/{lesson_id}/exercises").json()
    assert [e["kind"] for e in listed] == ["choice", "fill", "correct", "reorder", "transform"]
    assert [e["id"] for e in listed] == [e["id"] for e in added]
    assert listed[0]["choices"] == ["is", "are"]
    assert listed[2]["origin"] == "12/18 の日記より"
    # The answers stay on the server until the learner has answered.
    assert "answers" not in listed[0]
    lesson = client.get(f"/api/curriculum/lessons/{lesson_id}").json()
    assert lesson["exercise_count"] == 5


@pytest.mark.parametrize(
    ("index", "answer"),
    [
        (0, "is"),
        (1, " Is "),
        (2, "there are many disadvantages"),
        (3, "The people in my office are kind"),
        (4, "This bridge was built by them in 1990."),
    ],
)
def test_answers_are_checked_forgiving_case_spaces_and_the_last_full_stop(
    client: TestClient, index: int, answer: str
) -> None:
    exercise = _add(client, _lesson_id(client))[index]

    result = _answer(client, exercise["id"], answer)

    assert result["correct"] is True
    assert result["explanation"] == EXERCISES[index]["explanation"]


def test_a_wrong_answer_shows_what_was_expected(client: TestClient) -> None:
    exercise = _add(client, _lesson_id(client))[2]

    result = _answer(client, exercise["id"], "There is many disadvantage.")

    assert result["correct"] is False
    assert result["answers"] == ["There are many disadvantages."]


def test_a_miss_comes_back_tomorrow_and_a_hit_later_and_later(client: TestClient) -> None:
    exercise = _add(client, _lesson_id(client))[0]

    missed = _answer(client, exercise["id"], "are")
    assert missed["due_on"] == str(TODAY + timedelta(days=1))
    first = _answer(client, exercise["id"], "is")
    second = _answer(client, exercise["id"], "is")

    assert first["due_on"] == str(TODAY + timedelta(days=1))
    assert second["due_on"] == str(TODAY + timedelta(days=3))


def test_exercises_due_for_review_come_with_their_lesson(client: TestClient) -> None:
    lesson_id = _lesson_id(client)
    first, second, *_ = _add(client, lesson_id)
    _answer(client, first["id"], "are")
    _answer(client, second["id"], "is")
    # Never-answered exercises belong to their lesson, not to review.
    assert client.get("/api/curriculum/exercises/due").json() == []

    with_tomorrow = client.get(
        "/api/curriculum/exercises/due", params={"on": str(TODAY + timedelta(days=1))}
    ).json()

    assert [e["id"] for e in with_tomorrow] == [first["id"], second["id"]]
    assert with_tomorrow[0]["lesson"]["title"] == "主語と動詞の一致"
    assert with_tomorrow[0]["lesson"]["label"] == "第1章 3."


def test_claude_fixes_or_removes_an_exercise(client: TestClient) -> None:
    lesson_id = _lesson_id(client)
    exercise = _add(client, lesson_id)[0]

    fixed = client.patch(
        f"/api/curriculum/exercises/{exercise['id']}",
        json={"answers": ["is", "'s"], "explanation": "単数"},
    )
    assert fixed.status_code == 200
    assert _answer(client, exercise["id"], "'s")["correct"] is True

    assert client.delete(f"/api/curriculum/exercises/{exercise['id']}").status_code == 204
    assert len(client.get(f"/api/curriculum/lessons/{lesson_id}/exercises").json()) == 4


def test_an_exercise_needs_an_answer_and_choices_where_they_apply(client: TestClient) -> None:
    lesson_id = _lesson_id(client)
    url = f"/api/curriculum/lessons/{lesson_id}/exercises"
    no_answer = {**EXERCISES[1], "answers": []}
    no_choices = {**EXERCISES[0], "choices": []}

    assert client.post(url, json=[no_answer]).status_code == 422
    assert client.post(url, json=[no_choices]).status_code == 422


def test_misses_are_counted_per_lesson_for_weak_points(client: TestClient) -> None:
    lesson_id = _lesson_id(client)
    first, second, *_ = _add(client, lesson_id)
    _answer(client, first["id"], "are")
    _answer(client, second["id"], "are")
    _answer(client, second["id"], "is")

    [row] = client.get("/api/curriculum/weak-points").json()

    assert row["lesson"]["id"] == lesson_id
    assert (row["attempts"], row["misses"]) == (3, 2)


def test_claude_can_read_the_answers_to_review_its_exercises(client: TestClient) -> None:
    lesson_id = _lesson_id(client)
    _add(client, lesson_id)

    listed = client.get(
        f"/api/curriculum/lessons/{lesson_id}/exercises", params={"with_answers": True}
    ).json()

    assert listed[4]["answers"] == EXERCISES[4]["answers"]
    assert listed[0]["explanation"] == "everyone は単数扱い"
