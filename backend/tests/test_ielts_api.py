"""IELTS course: lessons and prompts written by Claude, essays written here and graded by Claude."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import VocabItem

pytestmark = pytest.mark.usefixtures("fixed_today")

ESSAY = (
    "Some people think that children should start school at a very young age. "
    "In my opinion, this has more drawbacks than benefits."
)


def _band(band: int) -> dict[str, Any]:
    return {"band": band, "comment": "理由"}


FEEDBACK: dict[str, Any] = {
    "corrected_text": ESSAY,
    "model_text": "It is often argued that children benefit from starting school early.",
    "model_translation": "子どもは早く学校を始めると得をするとよく言われる。",
    "comment": "立場は明確。具体例を足そう",
    "scores": {
        "task_response": _band(6),
        "coherence_cohesion": _band(6),
        "lexical_resource": _band(6),
        "grammatical_range_accuracy": _band(7),
    },
    "corrections": [
        {
            "original": "a very young age",
            "corrected": "an early age",
            "category": "naturalness",
            "explanation": "early age の方が自然",
        }
    ],
    "model_notes": [
        {"corrected": "", "model": "It is often argued that", "explanation": "導入の定型"}
    ],
    "words": [
        {
            "role": "suggested",
            "kind": "word",
            "headword": "drawback",
            "meaning_ja": "欠点",
            "part_of_speech": "名詞",
            "cefr": "B2",
            "example_sentence": "In my opinion, this has more drawbacks than benefits.",
            "example_translation": "私の意見では、利点より欠点の方が多い。",
        }
    ],
}


# Lessons: what a part asks, how it is scored and how to tackle it.


def test_a_lesson_is_kept_for_its_part_and_read_later(client: TestClient) -> None:
    created = client.post(
        "/api/ielts/lessons",
        json={"part": "writing_task2", "title": "Task 2 の基本", "body": "## 構成\n- 序論"},
    )

    assert created.status_code == 201
    lesson_id = created.json()["id"]
    listed = client.get("/api/ielts/lessons", params={"part": "writing_task2"}).json()
    assert [(item["id"], item["title"]) for item in listed] == [(lesson_id, "Task 2 の基本")]
    assert client.get("/api/ielts/lessons", params={"part": "reading_section1"}).json() == []
    assert client.get(f"/api/ielts/lessons/{lesson_id}").json()["body"] == "## 構成\n- 序論"


def test_a_lesson_is_rewritten_and_deleted(client: TestClient) -> None:
    lesson_id = client.post(
        "/api/ielts/lessons", json={"part": "writing_task2", "title": "基本", "body": "x"}
    ).json()["id"]

    patched = client.patch(f"/api/ielts/lessons/{lesson_id}", json={"body": "y"}).json()

    assert (patched["title"], patched["body"]) == ("基本", "y")
    assert client.delete(f"/api/ielts/lessons/{lesson_id}").status_code == 204
    assert client.get(f"/api/ielts/lessons/{lesson_id}").status_code == 404


def test_a_lesson_needs_a_known_part(client: TestClient) -> None:
    body = {"part": "writing_task9", "title": "x", "body": "x"}
    assert client.post("/api/ielts/lessons", json=body).status_code == 422


# Prompts to practise with, then essays written in the app.


def _prompt(client: TestClient) -> dict[str, Any]:
    [prompt] = client.post(
        "/api/ielts/prompts",
        json=[
            {
                "part": "writing_task2",
                "essay_type": "opinion",
                "prompt": "Some people think children should start school very young. "
                "To what extent do you agree or disagree?",
            }
        ],
    ).json()
    return prompt


def test_prompts_are_added_in_a_batch_and_listed_by_part(client: TestClient) -> None:
    prompt = _prompt(client)

    listed = client.get("/api/ielts/prompts", params={"part": "writing_task2"}).json()

    assert [p["id"] for p in listed] == [prompt["id"]]
    assert listed[0]["essay_type"] == "opinion"
    assert listed[0]["essay_count"] == 0


def test_an_essay_is_submitted_with_its_word_count_and_waits_for_grading(
    client: TestClient,
) -> None:
    prompt = _prompt(client)

    created = client.post(
        "/api/ielts/essays",
        json={"prompt_id": prompt["id"], "text": ESSAY, "seconds_spent": 1500},
    )

    assert created.status_code == 201
    essay = created.json()
    assert essay["prompt"] == prompt["prompt"]
    assert essay["word_count"] == 22
    assert essay["seconds_spent"] == 1500
    assert essay["feedback"] is None
    waiting = client.get("/api/ielts/essays", params={"status": "submitted"}).json()
    assert [(e["id"], e["overall_band"]) for e in waiting] == [(essay["id"], None)]
    assert client.get("/api/ielts/prompts").json()[0]["essay_count"] == 1


def test_an_empty_essay_is_not_submitted(client: TestClient) -> None:
    prompt = _prompt(client)
    body = {"prompt_id": prompt["id"], "text": "  "}
    assert client.post("/api/ielts/essays", json=body).status_code == 422


def test_claude_grades_an_essay_and_its_words_join_the_word_book(
    client: TestClient, db_session: Session
) -> None:
    prompt = _prompt(client)
    essay_id = client.post(
        "/api/ielts/essays", json={"prompt_id": prompt["id"], "text": ESSAY}
    ).json()["id"]

    graded = client.put(f"/api/ielts/essays/{essay_id}/feedback", json=FEEDBACK)

    assert graded.status_code == 200
    essay = graded.json()
    assert essay["feedback"]["overall_band"] == 6.5
    assert essay["feedback"]["corrections"][0]["corrected"] == "an early age"
    assert essay["feedback"]["model_notes"][0]["model"] == "It is often argued that"
    item = db_session.query(VocabItem).filter_by(headword="drawback").one()
    assert essay["words"] == [
        {
            "vocab_id": item.id,
            "role": "suggested",
            "kind": "word",
            "headword": "drawback",
            "meaning_ja": "欠点",
            "cefr": "B2",
            "ipa": None,
        }
    ]
    [context] = item.contexts
    assert (context.source, context.essay_id) == ("essay", essay_id)
    assert client.get("/api/ielts/essays", params={"status": "submitted"}).json() == []
    [done] = client.get("/api/ielts/essays", params={"status": "graded"}).json()
    assert done["overall_band"] == 6.5


def test_a_graded_essay_can_be_graded_again(client: TestClient) -> None:
    prompt = _prompt(client)
    essay_id = client.post(
        "/api/ielts/essays", json={"prompt_id": prompt["id"], "text": ESSAY}
    ).json()["id"]
    client.put(f"/api/ielts/essays/{essay_id}/feedback", json=FEEDBACK)

    again = client.put(
        f"/api/ielts/essays/{essay_id}/feedback", json={**FEEDBACK, "comment": "見直し"}
    ).json()

    assert again["feedback"]["comment"] == "見直し"
    assert len(again["words"]) == 1


def test_deleting_an_essay_keeps_its_words(client: TestClient, db_session: Session) -> None:
    prompt = _prompt(client)
    essay_id = client.post(
        "/api/ielts/essays", json={"prompt_id": prompt["id"], "text": ESSAY}
    ).json()["id"]
    client.put(f"/api/ielts/essays/{essay_id}/feedback", json=FEEDBACK)

    assert client.delete(f"/api/ielts/essays/{essay_id}").status_code == 204

    assert client.get(f"/api/ielts/essays/{essay_id}").status_code == 404
    item = db_session.query(VocabItem).filter_by(headword="drawback").one()
    db_session.refresh(item)
    assert item.contexts[0].essay_id is None


def test_an_essay_keeps_its_prompt_when_the_prompt_is_deleted(client: TestClient) -> None:
    prompt = _prompt(client)
    essay_id = client.post(
        "/api/ielts/essays", json={"prompt_id": prompt["id"], "text": ESSAY}
    ).json()["id"]

    assert client.delete(f"/api/ielts/prompts/{prompt['id']}").status_code == 204

    assert client.get(f"/api/ielts/essays/{essay_id}").json()["prompt"] == prompt["prompt"]
    assert client.get("/api/ielts/prompts").json() == []
