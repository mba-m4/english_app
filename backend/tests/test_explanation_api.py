"""The AI explanation shown under an answered question."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.ai import get_llm_factory
from app.main import app
from tests.fakes import FakeAnthropic, FixedLlmFactory, claude, tool_use_response
from tests.study_helpers import save, study_items, vocab

pytestmark = pytest.mark.usefixtures("fixed_today")

EXPLANATION: dict[str, Any] = {
    "point": "be動詞の後で主語の状態を表すので形容詞 exhausted",
    "grammar": "I'm ___ . の空欄は補語",
    "why_not": [{"choice": "hungry", "reason": "「おなかがすいた」で意味が違う"}],
    "word_notes": "tired より強い「くたくた」",
    "related": [{"expression": "worn out", "note": "口語でほぼ同じ"}],
}


@pytest.fixture
def fake() -> FakeAnthropic:
    fake = FakeAnthropic(tool_use_response(EXPLANATION, name="explain_answer"))
    app.dependency_overrides[get_llm_factory] = lambda: FixedLlmFactory(claude(fake))
    return fake


def _item_id(client: TestClient, db_session: Session) -> int:
    save(client, "疲れた", "I'm exhausted.", vocab("exhausted", "疲れ切った", "B1"))
    save(client, "おなかすいた", "I'm hungry.", vocab("hungry", "おなかがすいた"))
    return study_items(client, db_session)["exhausted"].id


def _explain(client: TestClient, item_id: int, selected: str | None) -> Any:
    return client.post(
        f"/api/study/{item_id}/explanation",
        json={
            "quiz_type": "cloze",
            "prompt": "I'm _____.",
            "hint": "疲れた",
            "choices": ["exhausted", "hungry"],
            "selected_answer": selected,
        },
    )


def test_a_question_is_explained_with_the_answer_the_server_knows(
    client: TestClient, db_session: Session, fake: FakeAnthropic
) -> None:
    response = _explain(client, _item_id(client, db_session), "hungry")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["point"] == EXPLANATION["point"]
    assert body["why_not"] == EXPLANATION["why_not"]
    assert body["cached"] is False
    sent = fake.calls[0]["messages"][0]["content"]
    assert "正解: exhausted" in sent
    assert "学習者の答え: hungry（不正解）" in sent
    assert "- 形容詞: 疲れ切った" in sent


def test_the_same_question_and_answer_is_explained_from_the_saved_copy(
    client: TestClient, db_session: Session, fake: FakeAnthropic
) -> None:
    item_id = _item_id(client, db_session)

    first = _explain(client, item_id, "hungry").json()
    again = _explain(client, item_id, "hungry").json()
    _explain(client, item_id, None)

    assert again == {**first, "cached": True}
    assert len(fake.calls) == 2  # the give-up is a different question to explain


def test_a_right_answer_is_graded_like_the_review(
    client: TestClient, db_session: Session, fake: FakeAnthropic
) -> None:
    item_id = _item_id(client, db_session)

    client.post(
        f"/api/study/{item_id}/explanation",
        json={
            "quiz_type": "ja_to_en_input",
            "prompt": "疲れ切った",
            "choices": [],
            "selected_answer": " Exhausted ",
        },
    )

    assert "学習者の答え:  Exhausted （正解）" in fake.calls[0]["messages"][0]["content"]


def test_a_missing_item_is_not_found(client: TestClient, fake: FakeAnthropic) -> None:
    response = _explain(client, 999, "hungry")

    assert response.status_code == 404
    assert fake.calls == []
