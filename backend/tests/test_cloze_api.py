from collections.abc import Generator
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.clock import get_today
from app.main import app
from app.services.study_service import cloze_of
from tests.test_study_api import _first_item

TODAY = date(2026, 10, 10)


@pytest.fixture(autouse=True)
def fixed_today() -> Generator[None, None, None]:
    app.dependency_overrides[get_today] = lambda: TODAY
    yield
    app.dependency_overrides.pop(get_today, None)


def _entry(client: TestClient, text: str, english: str, *examples: tuple[str, str]) -> None:
    body: dict[str, Any] = {
        "type": "phrase",
        "japanese_text": text,
        "expressions": [
            {
                "english_text": english,
                "formality": "casual",
                "source": "ai",
                "example_sentences": [
                    {"english_sentence": en, "japanese_translation": ja} for en, ja in examples
                ],
            }
        ],
    }
    client.post("/api/entries", json=body)


@pytest.mark.parametrize(
    ("english", "sentence", "blanked"),
    [
        ("I'm beat.", "I'm beat, let's go home.", "_____, let's go home."),
        ("What a pain.", "Redo it all? What a pain.", "Redo it all? _____."),
        ("deadline", "The Deadline is Friday.", "The _____ is Friday."),
        ("I’m tired!", "Honestly I'm tired today.", "Honestly _____ today."),
    ],
)
def test_cloze_blanks_the_expression_inside_its_example(
    english: str, sentence: str, blanked: str
) -> None:
    assert cloze_of(english, [(sentence, "訳")]) == (blanked, "訳")


def test_cloze_is_none_when_no_example_contains_the_expression() -> None:
    assert cloze_of("I'm exhausted.", [("I'm so tired.", "訳")]) is None
    assert cloze_of("I'm exhausted.", []) is None


def test_cloze_session_asks_to_fill_the_blank_with_a_hint(client: TestClient) -> None:
    _entry(client, "疲れた", "I'm beat.", ("I'm beat, let's go home.", "疲れた、帰ろう"))
    _entry(client, "むかつく", "So annoying!", ("He never listens.", "あいつ話聞かない"))
    _entry(client, "眠い", "I'm sleepy.", ("I'm sleepy now.", "もう眠い"))

    items = client.post("/api/study/session", json={"quiz_type": "cloze", "limit": 50}).json()[
        "items"
    ]

    tired = next(i for i in items if i["hint"] == "疲れた、帰ろう")
    assert tired["prompt"] == "_____, let's go home."
    assert tired["quiz_type"] == "cloze"
    assert "I'm beat" in tired["choices"]
    assert "I'm sleepy" in tired["choices"]
    # So annoying! does not appear in its example, so it is not asked.
    assert len(items) == 2


def test_cloze_review_grades_the_chosen_phrase(client: TestClient, db_session: Session) -> None:
    _entry(client, "疲れた", "I'm beat.", ("I'm beat, let's go home.", "疲れた、帰ろう"))
    item = _first_item(client, db_session)

    right = client.post(
        f"/api/study/{item.id}/review", json={"quiz_type": "cloze", "selected_answer": "I'm beat"}
    ).json()

    assert right["result"] == "correct"
    assert right["correct_answer"] == "I'm beat"
