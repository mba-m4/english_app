"""Today's menu: what to do today, top to bottom, sized by the time set for a day."""

from collections.abc import Generator
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.clock import get_today
from app.main import app
from tests.study_helpers import save, vocab

MONDAY = date(2026, 10, 12)
TUESDAY = date(2026, 10, 13)
SATURDAY = date(2026, 10, 10)
SUNDAY = date(2026, 10, 11)


@pytest.fixture
def on() -> Generator[Any, None, None]:
    def set_day(day: date) -> None:
        app.dependency_overrides[get_today] = lambda: day

    yield set_day
    app.dependency_overrides.pop(get_today, None)


def _menu(client: TestClient) -> dict[str, Any]:
    response = client.get("/api/today")
    assert response.status_code == 200
    return response.json()


def _keys(menu: dict[str, Any]) -> list[str]:
    return [item["key"] for item in menu["items"]]


def _write_first_lesson(client: TestClient) -> dict[str, Any]:
    [slot] = client.get(
        "/api/curriculum/lessons", params={"course": "grammar", "written": False, "limit": 1}
    ).json()
    client.patch(f"/api/curriculum/lessons/{slot['id']}", json={"body": "## 文型"})
    return slot


def test_a_monday_goes_words_lesson_ielts_words_diary_then_task_2(
    client: TestClient, on: Any
) -> None:
    on(MONDAY)
    save(client, "疲れた", "I'm exhausted.", vocab("exhausted", "疲れ切った"))
    lesson = _write_first_lesson(client)

    menu = _menu(client)

    assert _keys(menu) == [
        "words",
        "lesson",
        "lesson",
        "ielts_lesson",
        "ielts_vocab",
        "diary",
        "essay",
    ]
    words, next_lesson, second_lesson, _, _, diary, _ = menu["items"]
    assert "2. 品詞と語の位置" in second_lesson["detail"]
    assert words["to"] == "/study?start=today" and "新しい単語 1語" in words["detail"]
    assert next_lesson["to"] == f"/lessons/{lesson['id']}"
    assert next_lesson["title"] == "英文法"
    assert "1. 文型と語順" in next_lesson["detail"]
    assert diary["to"] == "/diary" and diary["done"] is False
    assert menu["total_minutes"] == sum(item["minutes"] for item in menu["items"])


def test_the_lesson_waits_for_claude_while_its_slot_is_empty(client: TestClient, on: Any) -> None:
    on(MONDAY)

    lesson = next(i for i in _menu(client)["items"] if i["key"] == "lesson")

    assert "英文法の講義を作って" in lesson["hint"]


def _essay(client: TestClient) -> dict[str, Any] | None:
    found = [i for i in _menu(client)["items"] if i["key"] == "essay"]
    return found[0] if found else None


def _ielts_lesson(client: TestClient) -> dict[str, Any]:
    return next(i for i in _menu(client)["items"] if i["key"] == "ielts_lesson")


def _ielts_slot(client: TestClient, part: str, title: str) -> dict[str, Any]:
    chapters = client.get("/api/curriculum/courses/ielts").json()["chapters"]
    chapter = next(c for c in chapters if c["key"] == part)
    return next(lesson for lesson in chapter["lessons"] if lesson["title"] == title)


def test_an_ielts_lesson_comes_every_day_waiting_for_claude_while_empty(
    client: TestClient, on: Any
) -> None:
    on(MONDAY)

    item = _ielts_lesson(client)

    assert item["title"] == "IELTS 講義"
    assert "Writing Task 1 1. Task 1（手紙）の全体像と書き方の手順" in item["detail"]
    assert "IELTS の講義を作って" in item["hint"]
    assert item["done"] is False


def test_a_written_ielts_lesson_comes_before_the_empty_slots(client: TestClient, on: Any) -> None:
    on(MONDAY)
    slot = _ielts_slot(client, "writing_task2", "Task 2 の全体像と書き方の手順")
    client.patch(f"/api/curriculum/lessons/{slot['id']}", json={"body": "## 5つの型"})

    item = _ielts_lesson(client)

    assert item["to"] == f"/lessons/{slot['id']}"
    assert "Writing Task 2 1." in item["detail"]
    assert item["hint"] is None


def test_an_ielts_lesson_read_today_stays_ticked(client: TestClient, on: Any) -> None:
    on(MONDAY)
    slot = _ielts_slot(client, "writing_task2", "Task 2 の全体像と書き方の手順")
    client.patch(f"/api/curriculum/lessons/{slot['id']}", json={"body": "## 5つの型"})
    client.put(f"/api/curriculum/lessons/{slot['id']}/read", json={"read": True})

    item = _ielts_lesson(client)

    assert item["to"] == f"/lessons/{slot['id']}" and item["done"] is True


def test_task_2_comes_every_day(client: TestClient, on: Any) -> None:
    for day in (MONDAY, TUESDAY, SATURDAY, SUNDAY):
        on(day)
        assert _essay(client) is not None, day


def test_task_2_asks_for_prompts_when_none_is_left_to_write(client: TestClient, on: Any) -> None:
    on(TUESDAY)
    essay = _essay(client)
    assert essay is not None and "お題を5つ作って" in essay["hint"]

    client.post(
        "/api/ielts/prompts",
        json=[{"part": "writing_task2", "essay_type": "opinion", "prompt": "Discuss."}],
    )

    essay = _essay(client)
    assert essay is not None and essay["hint"] is None


def test_task_2_is_ticked_once_an_essay_is_handed_in_today(client: TestClient, on: Any) -> None:
    on(TUESDAY)
    [prompt] = client.post(
        "/api/ielts/prompts",
        json=[{"part": "writing_task2", "essay_type": "opinion", "prompt": "Discuss."}],
    ).json()

    client.post("/api/ielts/essays", json={"prompt_id": prompt["id"], "text": "My essay."})

    essay = _essay(client)
    assert essay is not None and essay["done"] is True


def _review(client: TestClient) -> dict[str, Any] | None:
    found = [i for i in _menu(client)["items"] if i["key"] == "review"]
    return found[0] if found else None


def test_the_weekly_review_comes_on_sunday_only(client: TestClient, on: Any) -> None:
    on(SATURDAY)
    assert _review(client) is None

    on(SUNDAY)
    review = _review(client)

    assert review is not None
    assert review["title"] == "今週の振り返り" and review["done"] is False
    assert "今週の振り返りをして" in review["hint"]


def test_a_saved_review_ticks_sunday_and_is_kept(client: TestClient, on: Any) -> None:
    on(SUNDAY)

    saved = client.post(
        "/api/reviews",
        json={"summary": "冠詞のミスが多い", "focus": "冠詞と時制を重点的に"},
    )

    assert saved.status_code == 201
    assert saved.json()["week_end"] == str(SUNDAY)
    review = _review(client)
    assert review is not None and review["done"] is True
    assert "冠詞と時制を重点的に" in review["detail"]
    [kept] = client.get("/api/reviews").json()
    assert kept["summary"] == "冠詞のミスが多い"


def test_a_second_review_in_the_same_week_replaces_the_first(client: TestClient, on: Any) -> None:
    on(SUNDAY)
    client.post("/api/reviews", json={"summary": "a", "focus": "b"})
    client.post("/api/reviews", json={"summary": "c", "focus": "d"})

    assert [r["focus"] for r in client.get("/api/reviews").json()] == ["d"]


def test_a_missed_review_stays_into_the_next_week_after_a_week_of_study(
    client: TestClient, on: Any
) -> None:
    lesson = _write_first_lesson(client)
    [exercise] = client.post(
        f"/api/curriculum/lessons/{lesson['id']}/exercises",
        json=[{"kind": "fill", "prompt": "I ___ tired.", "answers": ["am"]}],
    ).json()
    on(SATURDAY)
    client.post(f"/api/curriculum/exercises/{exercise['id']}/attempts", json={"answer": "am"})

    on(MONDAY)
    review = _review(client)

    assert review is not None and review["title"] == "先週の振り返り"
    on(SUNDAY)
    client.post("/api/reviews", json={"summary": "x", "focus": "y"})
    on(MONDAY)
    assert _review(client) is None


def test_no_review_is_owed_for_a_week_without_study(client: TestClient, on: Any) -> None:
    on(MONDAY)

    assert _review(client) is None


def test_a_lesson_read_today_is_ticked(client: TestClient, on: Any) -> None:
    on(MONDAY)
    lesson = _write_first_lesson(client)
    client.put(f"/api/curriculum/lessons/{lesson['id']}/read", json={"read": True})

    item = next(i for i in _menu(client)["items"] if i["key"] == "lesson")

    assert item["done"] is True
    assert "1. 文型と語順" in item["detail"]


def test_grammar_review_shows_while_questions_are_due(client: TestClient, on: Any) -> None:
    lesson = _write_first_lesson(client)
    [exercise] = client.post(
        f"/api/curriculum/lessons/{lesson['id']}/exercises",
        json=[{"kind": "fill", "prompt": "I ___ tired.", "answers": ["am"]}],
    ).json()
    on(SATURDAY)
    client.post(f"/api/curriculum/exercises/{exercise['id']}/attempts", json={"answer": "is"})

    on(date(2026, 10, 11))
    [review] = [i for i in _menu(client)["items"] if i["key"] == "grammar_review"]

    assert review["to"] == "/grammar/review"
    assert "1問" in review["detail"] and review["done"] is False


def test_a_diary_written_today_ticks_the_diary(client: TestClient, on: Any) -> None:
    on(MONDAY)
    band = {"band": 6, "comment": ""}
    names = (
        "task_response",
        "coherence_cohesion",
        "lexical_resource",
        "grammatical_range_accuracy",
    )
    client.post(
        "/api/diaries",
        json={
            "written_on": str(MONDAY),
            "original_text": "I go park.",
            "corrected_text": "I went to the park.",
            "model_text": "I went to the park.",
            "scores": {name: band for name in names},
        },
    )

    [diary] = [i for i in _menu(client)["items"] if i["key"] == "diary"]

    assert diary["done"] is True
