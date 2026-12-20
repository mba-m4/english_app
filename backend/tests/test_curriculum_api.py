"""Courses laid out as a syllabus first; Claude fills the lessons in later, one slot at a time."""

from typing import Any

from fastapi.testclient import TestClient


def _syllabus(client: TestClient, course: str = "grammar") -> dict[str, Any]:
    response = client.get(f"/api/curriculum/courses/{course}")
    assert response.status_code == 200
    return response.json()


def _lessons(syllabus: dict[str, Any]) -> list[dict[str, Any]]:
    return [lesson for chapter in syllabus["chapters"] for lesson in chapter["lessons"]]


def test_the_grammar_syllabus_is_laid_out_on_first_look(client: TestClient) -> None:
    syllabus = _syllabus(client)

    chapters = syllabus["chapters"]
    assert [c["label"] for c in chapters[:2]] == ["第1章", "第2章"]
    assert chapters[0]["title"] == "文の基本"
    assert chapters[-1]["personal"] is True and chapters[-1]["label"] == "あなた専用"
    lessons = [lesson for c in chapters if not c["personal"] for lesson in c["lessons"]]
    assert len(lessons) == 78
    first = lessons[0]
    assert (first["label"], first["title"], first["cefr"]) == ("1.", "文型と語順", "A2")
    assert first["written"] is False and first["read"] is False
    assert any(lesson["focus"] for lesson in lessons)
    # Asking again does not lay it out twice.
    assert len(_lessons(_syllabus(client))) == 78


def test_ielts_has_a_chapter_per_part(client: TestClient) -> None:
    chapters = _syllabus(client, "ielts")["chapters"]

    assert [c["key"] for c in chapters][:2] == ["writing_task1", "writing_task2"]
    assert chapters[1]["title"] == "Writing Task 2"


def test_ielts_parts_are_laid_out_with_lesson_slots_numbered_per_part(
    client: TestClient,
) -> None:
    chapters = _syllabus(client, "ielts")["chapters"]

    assert all(c["lessons"] for c in chapters)
    task2 = chapters[1]["lessons"]
    assert [(lesson["label"], lesson["title"]) for lesson in task2[:2]] == [
        ("1.", "Task 2 の全体像と書き方の手順"),
        ("2.", "opinion 型の書き方"),
    ]
    assert task2[0]["written"] is False
    [first] = client.get(
        "/api/curriculum/lessons", params={"course": "ielts", "written": False, "limit": 1}
    ).json()
    assert first["chapter_title"] == "Writing Task 1"


def test_an_unknown_course_is_not_found(client: TestClient) -> None:
    assert client.get("/api/curriculum/courses/cooking").status_code == 422


def test_claude_fills_the_next_empty_slots_in_order(client: TestClient) -> None:
    [first, second] = client.get(
        "/api/curriculum/lessons", params={"course": "grammar", "written": False, "limit": 2}
    ).json()
    assert (first["title"], second["title"]) == ("文型と語順", "品詞と語の位置")
    assert first["chapter_title"] == "文の基本"

    written = client.patch(f"/api/curriculum/lessons/{first['id']}", json={"body": "## SVO"})

    assert written.json()["body"] == "## SVO"
    [after] = client.get(
        "/api/curriculum/lessons", params={"course": "grammar", "written": False, "limit": 1}
    ).json()
    assert after["id"] == second["id"]
    assert _lessons(_syllabus(client))[0]["written"] is True


def test_a_lesson_knows_its_place_and_neighbours(client: TestClient) -> None:
    lessons = _lessons(_syllabus(client))

    lesson = client.get(f"/api/curriculum/lessons/{lessons[6]['id']}").json()

    assert lesson["label"] == "第2章 7."
    assert lesson["title"] == "現在形と現在進行形・状態動詞"
    assert lesson["course"] == "grammar"
    assert lesson["chapter_key"] is None
    assert lesson["prev_id"] == lessons[5]["id"]
    assert lesson["next_id"] == lessons[7]["id"]
    assert lesson["body"] is None


def test_a_remedial_lesson_is_added_to_the_personal_chapter(client: TestClient) -> None:
    personal = _syllabus(client)["chapters"][-1]

    added = client.post(
        f"/api/curriculum/chapters/{personal['id']}/lessons",
        json={"title": "日記に多い冠詞の間違い", "cefr": "B1", "goal": "a/the の抜け"},
    )

    assert added.status_code == 201
    assert added.json()["label"] == "あなた専用 1."
    assert added.json()["goal"] == "a/the の抜け"
    assert [x["title"] for x in _syllabus(client)["chapters"][-1]["lessons"]] == [
        "日記に多い冠詞の間違い"
    ]


def test_a_lesson_is_added_after_another(client: TestClient) -> None:
    chapter = _syllabus(client)["chapters"][0]
    after = chapter["lessons"][0]

    client.post(
        f"/api/curriculum/chapters/{chapter['id']}/lessons",
        json={"title": "be動詞", "cefr": "A2", "after_lesson_id": after["id"]},
    )

    titles = [x["title"] for x in _syllabus(client)["chapters"][0]["lessons"]]
    assert titles[:3] == ["文型と語順", "be動詞", "品詞と語の位置"]
    # Numbers follow the order, so every later lesson moves up by one.
    assert _lessons(_syllabus(client))[-1]["label"] == "79."


def test_lessons_are_reordered_and_moved_between_chapters(client: TestClient) -> None:
    chapters = _syllabus(client)["chapters"]
    first, second = chapters[0]["lessons"][:2]

    client.post(f"/api/curriculum/lessons/{first['id']}/move", json={"position": 1})
    assert [x["id"] for x in _syllabus(client)["chapters"][0]["lessons"][:2]] == [
        second["id"],
        first["id"],
    ]

    client.post(
        f"/api/curriculum/lessons/{first['id']}/move",
        json={"chapter_id": chapters[1]["id"], "position": 0},
    )
    moved = _syllabus(client)["chapters"]
    assert first["id"] not in [x["id"] for x in moved[0]["lessons"]]
    assert moved[1]["lessons"][0]["id"] == first["id"]


def test_a_lesson_is_deleted(client: TestClient) -> None:
    lesson = _lessons(_syllabus(client))[0]

    assert client.delete(f"/api/curriculum/lessons/{lesson['id']}").status_code == 204

    assert client.get(f"/api/curriculum/lessons/{lesson['id']}").status_code == 404
    assert len(_lessons(_syllabus(client))) == 77


def test_questions_asked_while_reading_are_kept_with_the_lesson(client: TestClient) -> None:
    lesson = _lessons(_syllabus(client))[0]
    url = f"/api/curriculum/lessons/{lesson['id']}/notes"

    client.post(url, json={"question": "SVOC って？", "answer": "make me happy の形"})
    noted = client.post(url, json={"question": "SVOO は？", "answer": "give me a book"}).json()

    assert noted["notes"].index("SVOC って？") < noted["notes"].index("SVOO は？")
    assert "make me happy の形" in noted["notes"]


def test_a_lesson_is_marked_read(client: TestClient) -> None:
    lesson = _lessons(_syllabus(client))[0]
    url = f"/api/curriculum/lessons/{lesson['id']}/read"

    assert client.put(url, json={"read": True}).json()["read"] is True
    assert _lessons(_syllabus(client))[0]["read"] is True
    assert client.put(url, json={"read": False}).json()["read"] is False


def test_a_diary_correction_points_to_its_grammar_lesson(client: TestClient) -> None:
    lesson = _lessons(_syllabus(client))[2]
    band = {"band": 6, "comment": ""}
    scores = {
        name: band
        for name in (
            "task_response",
            "coherence_cohesion",
            "lexical_resource",
            "grammatical_range_accuracy",
        )
    }
    diary = client.post(
        "/api/diaries",
        json={
            "original_text": "There is many people.",
            "corrected_text": "There are many people.",
            "model_text": "Lots of people were there.",
            "scores": scores,
            "corrections": [
                {
                    "original": "is",
                    "corrected": "are",
                    "category": "grammar",
                    "explanation": "people は複数",
                    "lesson_id": lesson["id"],
                },
                {
                    "original": "x",
                    "corrected": "y",
                    "category": "spelling",
                    "explanation": "綴り",
                    "lesson_id": 99999,
                },
            ],
        },
    ).json()

    fixed, unknown = diary["corrections"]
    assert fixed["lesson"] == {
        "id": lesson["id"],
        "label": "第1章 3.",
        "title": "主語と動詞の一致",
    }
    assert unknown["lesson"] is None
