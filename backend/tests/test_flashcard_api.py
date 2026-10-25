import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.study_helpers import save, study_items, vocab

pytestmark = pytest.mark.usefixtures("fixed_today")


def _seed(client: TestClient) -> None:
    save(client, "勝った", "We beat them.", vocab("beat", "打ち負かす", "A2"))
    save(client, "くたくた", "I'm beat.", vocab("beat", "くたくたの", "B2"))


def test_flashcards_show_the_word_with_its_meanings_on_the_back(client: TestClient) -> None:
    _seed(client)

    [card] = client.post("/api/study/session", json={"quiz_type": "flashcard"}).json()["items"]

    assert card["prompt"] == "beat"
    assert card["answer"] == "打ち負かす／くたくたの"
    assert card["choices"] == []


def test_flashcard_self_grade_drives_the_schedule(client: TestClient, db_session: Session) -> None:
    _seed(client)
    item = study_items(client, db_session)["beat"]

    easy = client.post(
        f"/api/study/{item.id}/review", json={"quiz_type": "flashcard", "self_grade": "easy"}
    ).json()
    again = client.post(
        f"/api/study/{item.id}/review", json={"quiz_type": "flashcard", "self_grade": "again"}
    ).json()

    assert easy["result"] == "correct"
    assert again["result"] == "incorrect"
    assert again["interval_days"] == 1


def test_self_grade_is_only_for_flashcards(client: TestClient, db_session: Session) -> None:
    _seed(client)
    item = study_items(client, db_session)["beat"]

    no_grade = client.post(f"/api/study/{item.id}/review", json={"quiz_type": "flashcard"})
    graded_choice = client.post(
        f"/api/study/{item.id}/review",
        json={"quiz_type": "ja_to_en", "selected_answer": "beat", "self_grade": "good"},
    )

    assert no_grade.status_code == 422
    assert graded_choice.status_code == 422
