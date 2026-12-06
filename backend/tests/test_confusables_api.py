"""Look-alike words the AI suggests, offered as wrong choices like TOEIC does."""

import json
import random
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.ai import get_llm_factory
from app.main import app
from app.models import VocabItem
from app.services import study_service
from app.services.ai_service import list_confusables
from tests.fakes import FakeAnthropic, FixedLlmFactory, claude, tool_use_response
from tests.study_helpers import save, seed_feelings, vocab

pytestmark = pytest.mark.usefixtures("fixed_today")


def _confusables(*words: tuple[str, list[tuple[str, str]]]) -> Any:
    return tool_use_response(
        {
            "words": [
                {"headword": h, "confusables": [{"word": w, "meaning_ja": m} for w, m in cs]}
                for h, cs in words
            ]
        },
        name="list_confusables",
    )


EXHAUSTED = (
    "exhausted",
    [("exhaustive", "徹底的な"), ("exhaust", "排気ガス"), ("exhausting", "疲れさせる")],
)


def test_list_confusables_sends_words_with_meanings() -> None:
    fake = FakeAnthropic(_confusables(EXHAUSTED))

    result = list_confusables(claude(fake), [("exhausted", ["疲れ切った"])], "claude-haiku-4-5")

    assert result == {"exhausted": [{"word": w, "meaning_ja": m} for w, m in EXHAUSTED[1]]}
    assert "exhausted: 疲れ切った" in fake.calls[0]["messages"][0]["content"]


@pytest.fixture
def fake() -> FakeAnthropic:
    fake = FakeAnthropic(_confusables(EXHAUSTED))
    app.dependency_overrides[get_llm_factory] = lambda: FixedLlmFactory(claude(fake))
    return fake


def test_missing_confusables_are_filled_once(
    client: TestClient, db_session: Session, fake: FakeAnthropic
) -> None:
    seed_feelings(client)

    first = client.post("/api/vocab/confusables").json()
    again = client.post("/api/vocab/confusables").json()

    assert first["remaining"] == 0 and first["filled"] == 1
    assert again == {"filled": 0, "remaining": 0}
    assert len(fake.calls) == 1
    # Only words that can be studied (they have a meaning) are asked about.
    sent = fake.calls[0]["messages"][0]["content"]
    assert "exhausted: 疲れ切った" in sent and "I:" not in sent
    stored = db_session.query(VocabItem).filter_by(headword="exhausted").one().confusables
    assert json.loads(stored or "[]")[0]["word"] == "exhaustive"


def test_look_alikes_are_offered_as_wrong_choices(
    client: TestClient, fake: FakeAnthropic, monkeypatch: pytest.MonkeyPatch
) -> None:
    seed_feelings(client)
    client.post("/api/vocab/confusables")
    monkeypatch.setattr(study_service, "_rng", random.Random(0))

    [ja] = [
        i
        for i in client.post("/api/study/session", json={"quiz_type": "ja_to_en"}).json()["items"]
        if i["prompt"] == "疲れ切った"
    ]
    [en] = [
        i
        for i in client.post("/api/study/session", json={"quiz_type": "en_to_ja"}).json()["items"]
        if i["prompt"] == "exhausted"
    ]

    assert len(ja["choices"]) == 4
    assert len({"exhaustive", "exhaust", "exhausting"} & set(ja["choices"])) == 2
    assert len({"徹底的な", "排気ガス", "疲れさせる"} & set(en["choices"])) == 2


def test_a_look_alike_that_is_also_right_is_never_offered(
    client: TestClient, fake: FakeAnthropic
) -> None:
    save(client, "疲れた", "I'm exhausted.", vocab("exhausted", "疲れ切った", "B1"))
    save(client, "くたくた", "I'm beat.", vocab("beat", "くたくたの"))
    fake._results = [_confusables(("exhausted", [("beat", "くたくたの"), ("x", "疲れ切った")]))]
    client.post("/api/vocab/confusables")

    for _ in range(5):
        [en] = [
            i
            for i in client.post("/api/study/session", json={"quiz_type": "en_to_ja"}).json()[
                "items"
            ]
            if i["prompt"] == "exhausted"
        ]
        assert en["choices"].count("疲れ切った") == 1


def test_function_words_keep_choices_from_the_word_book(
    client: TestClient, db_session: Session, fake: FakeAnthropic
) -> None:
    save(client, "私に", "Tell me.", vocab("me", "私を"), vocab("tell", "伝える"))
    db_session.query(VocabItem).filter_by(headword="me").one().meanings[0].part_of_speech = "代名詞"
    db_session.commit()

    client.post("/api/vocab/confusables")

    sent = fake.calls[0]["messages"][0]["content"]
    assert "tell: 伝える" in sent and "me:" not in sent
    assert db_session.query(VocabItem).filter_by(headword="me").one().confusables == "[]"


def test_a_look_alike_choice_comes_with_its_meaning(
    client: TestClient, fake: FakeAnthropic, monkeypatch: pytest.MonkeyPatch
) -> None:
    seed_feelings(client)
    client.post("/api/vocab/confusables")

    [ja] = [
        i
        for i in client.post("/api/study/session", json={"quiz_type": "ja_to_en"}).json()["items"]
        if i["prompt"] == "疲れ切った"
    ]

    notes = {"exhaustive": "徹底的な", "exhaust": "排気ガス", "exhausting": "疲れさせる"}
    for choice in set(ja["choices"]) & set(notes):
        assert ja["choice_notes"][choice] == notes[choice]
