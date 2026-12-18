"""An English diary, written and corrected with Claude and kept here to look back on."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import VocabItem

pytestmark = pytest.mark.usefixtures("fixed_today")

ORIGINAL = "Today I go to the park. It was very relax."
CORRECTED = "Today I went to the park. It was very relaxing."


def _diary(**changes: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "written_on": "2026-12-07",
        "original_text": ORIGINAL,
        "corrected_text": CORRECTED,
        "model_text": "I spent a relaxing afternoon at the park today.",
        "model_translation": "今日は公園でのんびりした午後を過ごした。",
        "comment": "過去形と形容詞の形に気をつけよう",
        "scores": {
            "task_response": {"band": 6, "comment": "伝えたいことは伝わる"},
            "coherence_cohesion": {"band": 6, "comment": "つなぎ言葉が少ない"},
            "lexical_resource": {"band": 5, "comment": "relax/relaxing の混同"},
            "grammatical_range_accuracy": {"band": 6, "comment": "時制の誤り"},
        },
        "corrections": [
            {
                "original": "go",
                "corrected": "went",
                "category": "grammar",
                "explanation": "今日のすでに終わったことなので過去形",
            },
            {
                "original": "relax",
                "corrected": "relaxing",
                "category": "vocabulary",
                "explanation": "relax は動詞。「くつろげる」は形容詞 relaxing",
            },
        ],
        "model_notes": [
            {
                "corrected": "Today I went to the park.",
                "model": "I spent a relaxing afternoon at the park today.",
                "explanation": "「行った」だけでなく、どう過ごしたかまで1文で伝わる",
            }
        ],
        "words": [
            {
                "role": "used",
                "kind": "word",
                "headword": "park",
                "meaning_ja": "公園",
                "part_of_speech": "名詞",
                "cefr": "A1",
                "example_sentence": "Today I went to the park.",
                "example_translation": "今日、公園に行った。",
            },
            {
                "role": "suggested",
                "kind": "word",
                "headword": "relaxing",
                "meaning_ja": "くつろげる",
                "part_of_speech": "形容詞",
                "cefr": "B1",
                "example_sentence": "I spent a relaxing afternoon at the park today.",
                "example_translation": "今日は公園でのんびりした午後を過ごした。",
            },
        ],
    }
    return {**body, **changes}


def test_a_corrected_diary_is_kept_with_its_ielts_bands(client: TestClient) -> None:
    created = client.post("/api/diaries", json=_diary())

    assert created.status_code == 201
    diary = client.get(f"/api/diaries/{created.json()['id']}").json()
    assert diary["original_text"] == ORIGINAL
    assert diary["corrected_text"] == CORRECTED
    assert diary["model_translation"] == "今日は公園でのんびりした午後を過ごした。"
    assert [c["corrected"] for c in diary["corrections"]] == ["went", "relaxing"]
    assert diary["scores"]["lexical_resource"] == {"band": 5, "comment": "relax/relaxing の混同"}
    # IELTS: the mean of the four, to the nearest half band (5.75 → 6.0).
    assert diary["overall_band"] == 6.0


@pytest.mark.parametrize(("bands", "overall"), [((6, 6, 6, 7), 6.5), ((6, 6, 6, 5), 6.0)])
def test_the_overall_band_rounds_quarters_up(
    client: TestClient, bands: tuple[int, ...], overall: float
) -> None:
    names = [
        "task_response",
        "coherence_cohesion",
        "lexical_resource",
        "grammatical_range_accuracy",
    ]
    scores = {n: {"band": b, "comment": ""} for n, b in zip(names, bands, strict=True)}

    diary = client.post("/api/diaries", json=_diary(scores=scores)).json()

    assert diary["overall_band"] == overall


def test_bands_are_whole_numbers_up_to_nine(client: TestClient) -> None:
    scores = _diary()["scores"]
    for band in (6.5, 10):
        bad = {**scores, "task_response": {"band": band, "comment": ""}}
        assert client.post("/api/diaries", json=_diary(scores=bad)).status_code == 422


def test_the_words_go_into_the_word_book_with_the_diary_as_their_example(
    client: TestClient, db_session: Session
) -> None:
    diary = client.post("/api/diaries", json=_diary()).json()

    assert [(w["headword"], w["role"], w["meaning_ja"]) for w in diary["words"]] == [
        ("park", "used", "公園"),
        ("relaxing", "suggested", "くつろげる"),
    ]
    item = db_session.query(VocabItem).filter_by(headword="relaxing").one()
    assert diary["words"][1]["vocab_id"] == item.id
    [context] = item.contexts
    assert context.source == "diary" and context.diary_id == diary["id"]
    detail = client.get(f"/api/vocab/{item.id}").json()
    assert detail["contexts"][0]["diary_id"] == diary["id"]


def test_a_known_word_is_not_registered_twice(client: TestClient, db_session: Session) -> None:
    client.post("/api/diaries", json=_diary())
    client.post("/api/diaries", json=_diary(written_on="2026-12-08"))

    assert db_session.query(VocabItem).filter_by(headword="park").count() == 1


def test_diaries_are_listed_newest_first(client: TestClient) -> None:
    client.post("/api/diaries", json=_diary(written_on="2026-12-01"))
    client.post("/api/diaries", json=_diary(written_on="2026-12-05"))

    diaries = client.get("/api/diaries").json()

    assert [d["written_on"] for d in diaries] == ["2026-12-05", "2026-12-01"]
    assert diaries[0]["overall_band"] == 6.0
    assert diaries[0]["excerpt"].startswith("Today I went to the park.")
    assert diaries[0]["word_count"] == 2


def test_the_date_defaults_to_today(client: TestClient) -> None:
    body = _diary()
    del body["written_on"]

    assert client.post("/api/diaries", json=body).json()["written_on"] == "2026-10-10"


def test_parts_of_a_diary_are_corrected_later(client: TestClient) -> None:
    diary_id = client.post("/api/diaries", json=_diary()).json()["id"]

    updated = client.patch(
        f"/api/diaries/{diary_id}",
        json={
            "model_translation": "公園でくつろいだ。",
            "corrections": [
                {"original": "go", "corrected": "went", "category": "grammar", "explanation": "x"}
            ],
        },
    ).json()

    assert updated["model_translation"] == "公園でくつろいだ。"
    assert len(updated["corrections"]) == 1
    assert updated["corrected_text"] == CORRECTED  # left as it was
    assert len(updated["words"]) == 2


def test_deleting_a_diary_keeps_its_words(client: TestClient, db_session: Session) -> None:
    diary_id = client.post("/api/diaries", json=_diary()).json()["id"]

    assert client.delete(f"/api/diaries/{diary_id}").status_code == 204

    assert client.get(f"/api/diaries/{diary_id}").status_code == 404
    item = db_session.query(VocabItem).filter_by(headword="park").one()
    db_session.refresh(item)
    assert item.contexts[0].diary_id is None
    assert client.delete(f"/api/diaries/{diary_id}").status_code == 404


def test_the_ai_version_says_why_it_reads_better_than_the_correction(client: TestClient) -> None:
    diary = client.post("/api/diaries", json=_diary()).json()

    assert diary["model_notes"] == [
        {
            "id": diary["model_notes"][0]["id"],
            "corrected": "Today I went to the park.",
            "model": "I spent a relaxing afternoon at the park today.",
            "explanation": "「行った」だけでなく、どう過ごしたかまで1文で伝わる",
        }
    ]


def test_why_the_ai_version_is_better_is_added_to_an_older_diary(client: TestClient) -> None:
    body = _diary()
    del body["model_notes"]
    diary_id = client.post("/api/diaries", json=body).json()["id"]
    assert client.get(f"/api/diaries/{diary_id}").json()["model_notes"] == []

    note = {"corrected": "", "model": "in the shade of a tree", "explanation": "情景が浮かぶ"}
    updated = client.patch(f"/api/diaries/{diary_id}", json={"model_notes": [note]}).json()

    assert [(n["model"], n["corrected"]) for n in updated["model_notes"]] == [
        ("in the shade of a tree", "")
    ]
    assert len(updated["corrections"]) == 2  # left as it was
