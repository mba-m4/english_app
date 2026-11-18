"""How far each section (book / chapter) of the word book has been learned."""

from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.study_helpers import save, study_items, vocab

pytestmark = pytest.mark.usefixtures("fixed_today")

NONE = {"new": 0, "forgotten": 0, "learning": 0, "remembered": 0}


@pytest.fixture
def seeded(client: TestClient, db_session: Session) -> int:
    daily = client.post("/api/tags", json={"name": "日常"}).json()["id"]
    save(client, "眠い", "Sleepy.", vocab("sleepy", "眠い", "A2"), tag_ids=[daily])
    save(client, "おなかすいた", "Hungry.", vocab("hungry", "おなかがすいた", "A1"))
    save(
        client,
        "イライラする",
        "Nerves.",
        vocab("get on someone's nerves", "イライラさせる", "B2", kind="idiom", surface="Nerves"),
    )
    items = study_items(client, db_session)
    # sleepy: remembered (long interval, reviewed recently).
    items["sleepy"].repetitions, items["sleepy"].interval_days = 4, 30
    items["sleepy"].last_reviewed_at = datetime(2026, 10, 5, 3)
    items["sleepy"].due_date = date(2026, 11, 4)
    # hungry: answered wrong today.
    items["hungry"].interval_days = 1
    items["hungry"].last_reviewed_at = datetime(2026, 10, 10, 1)
    db_session.commit()
    return int(daily)


def test_progress_counts_the_learning_states_of_every_section(
    client: TestClient, seeded: int
) -> None:
    body = client.get("/api/study/progress").json()

    # "nerve" comes from the splitter without a meaning: it is still a word to learn.
    assert body["all"] == {**NONE, "new": 2, "forgotten": 1, "remembered": 1}
    assert body["kinds"]["word"] == {**NONE, "new": 1, "forgotten": 1, "remembered": 1}
    assert body["kinds"]["idiom"] == {**NONE, "new": 1}
    assert body["cefr"]["A1"] == {**NONE, "forgotten": 1}
    assert body["cefr"]["A2"] == {**NONE, "remembered": 1}
    assert body["cefr"]["C2"] == NONE
    assert body["cefr"]["none"] == {**NONE, "new": 1}
    assert body["tags"] == {str(seeded): {**NONE, "remembered": 1}}
    # Words with at least one scene, for the シーン別 tile (each word counted once).
    assert body["tagged"] == {**NONE, "remembered": 1}


def test_progress_of_the_words_registered_today(
    client: TestClient, seeded: int, db_session: Session
) -> None:
    items = study_items(client, db_session)
    items["sleepy"].vocab_item.created_at = datetime(2026, 9, 1)
    db_session.commit()

    body = client.get("/api/study/progress").json()

    assert body["added_today"] == {**NONE, "new": 2, "forgotten": 1}


def test_progress_of_an_empty_word_book(client: TestClient) -> None:
    body = client.get("/api/study/progress").json()

    assert body["all"] == NONE
    assert body["tags"] == {}
    assert body["tagged"] == NONE
