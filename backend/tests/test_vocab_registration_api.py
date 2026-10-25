from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import VocabItem


def _vocab(surface: str, headword: str, meaning: str, cefr: str, kind: str = "word") -> Any:
    return {
        "surface": surface,
        "headword": headword,
        "kind": kind,
        "part_of_speech": "phrase" if kind == "idiom" else "adjective",
        "meaning_ja": meaning,
        "cefr": cefr,
    }


def _create(
    client: TestClient,
    english_text: str,
    vocabulary: list[Any] | None = None,
    japanese_text: str = "疲れた",
    tag_ids: list[int] | None = None,
) -> Any:
    response = client.post(
        "/api/entries",
        json={
            "type": "phrase",
            "japanese_text": japanese_text,
            "tag_ids": tag_ids or [],
            "expressions": [
                {
                    "english_text": english_text,
                    "formality": "neutral",
                    "source": "ai",
                    "vocabulary": vocabulary or [],
                }
            ],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _items(db: Session) -> dict[tuple[str, str], VocabItem]:
    db.expire_all()
    return {(i.kind, i.headword): i for i in db.scalars(select(VocabItem))}


def test_saving_a_phrase_registers_every_word_in_it(
    client: TestClient, db_session: Session
) -> None:
    entry = _create(client, "I'm so hungry.")

    items = _items(db_session)
    assert set(items) == {("word", "I"), ("word", "be"), ("word", "so"), ("word", "hungry")}
    hungry = items[("word", "hungry")]
    assert hungry.cefr is None
    assert hungry.meanings == []
    [occurrence] = hungry.occurrences
    assert occurrence.expression_id == entry["expressions"][0]["id"]


def test_ai_vocabulary_supplies_meaning_level_and_headword(
    client: TestClient, db_session: Session
) -> None:
    _create(client, "I'm exhausted.", [_vocab("exhausted", "exhausted", "疲れ切った", "B1")])

    items = _items(db_session)
    assert ("word", "exhaust") not in items
    exhausted = items[("word", "exhausted")]
    assert exhausted.cefr == "B1"
    [meaning] = exhausted.meanings
    assert (meaning.meaning_ja, meaning.part_of_speech) == ("疲れ切った", "adjective")
    assert exhausted.occurrences[0].meaning_id == meaning.id


def test_idioms_are_registered_separately_from_words(
    client: TestClient, db_session: Session
) -> None:
    _create(
        client,
        "He's getting on my nerves.",
        [
            _vocab(
                "getting on my nerves", "Get on someone's nerves", "イライラさせる", "B2", "idiom"
            )
        ],
    )

    items = _items(db_session)
    idiom = items[("idiom", "get on someone's nerves")]
    assert idiom.cefr == "B2"
    assert [m.meaning_ja for m in idiom.meanings] == ["イライラさせる"]
    assert ("word", "nerve") in items


def test_known_words_are_not_registered_twice_but_link_the_new_phrase(
    client: TestClient, db_session: Session
) -> None:
    _create(client, "I'm hungry.", [_vocab("hungry", "hungry", "おなかがすいた", "A1")])
    second = _create(
        client,
        "Are you hungry?",
        [_vocab("hungry", "hungry", "おなかがすいた", "A1")],
        japanese_text="おなかすいた？",
    )

    items = _items(db_session)
    hungry = items[("word", "hungry")]
    assert [m.meaning_ja for m in hungry.meanings] == ["おなかがすいた"]
    assert len(hungry.occurrences) == 2
    assert second["expressions"][0]["id"] in {o.expression_id for o in hungry.occurrences}
    assert len([k for k in items if k == ("word", "hungry")]) == 1


def test_a_new_sense_adds_a_meaning_to_the_known_word(
    client: TestClient, db_session: Session
) -> None:
    _create(client, "We beat them.", [_vocab("beat", "beat", "打ち負かす", "A2")])
    _create(
        client, "I'm beat.", [_vocab("beat", "beat", "疲れ切った", "B2")], japanese_text="くたくた"
    )

    beat = _items(db_session)[("word", "beat")]
    assert [m.meaning_ja for m in beat.meanings] == ["打ち負かす", "疲れ切った"]
    # The level from the first registration stays.
    assert beat.cefr == "A2"


def test_an_undetermined_level_is_filled_in_later(client: TestClient, db_session: Session) -> None:
    _create(client, "I'm hungry.")
    _create(
        client,
        "Hungry?",
        [_vocab("Hungry", "hungry", "おなかがすいた", "A1")],
        japanese_text="おなかすいた？",
    )

    assert _items(db_session)[("word", "hungry")].cefr == "A1"


def test_a_word_repeated_across_expressions_of_one_entry_is_registered_once(
    client: TestClient, db_session: Session
) -> None:
    client.post(
        "/api/entries",
        json={
            "type": "phrase",
            "japanese_text": "疲れた",
            "expressions": [
                {"english_text": "I'm hungry.", "formality": "neutral", "source": "ai"},
                {"english_text": "I'm so hungry.", "formality": "casual", "source": "ai"},
            ],
        },
    )

    hungry = [i for (_, h), i in _items(db_session).items() if h == "hungry"]
    assert len(hungry) == 1
    assert len(hungry[0].occurrences) == 2


def test_the_entry_scene_tags_carry_over_to_its_words(
    client: TestClient, db_session: Session
) -> None:
    daily = client.post("/api/tags", json={"name": "日常"}).json()
    _create(client, "I'm hungry.", tag_ids=[daily["id"]])

    assert [t.name for t in _items(db_session)[("word", "hungry")].tags] == ["日常"]


def test_adding_expressions_to_an_entry_registers_their_words(
    client: TestClient, db_session: Session
) -> None:
    entry = _create(client, "I'm tired.")

    response = client.post(
        f"/api/entries/{entry['id']}/expressions",
        json={
            "expressions": [
                {
                    "english_text": "I'm beat.",
                    "formality": "casual",
                    "source": "ai",
                    "vocabulary": [_vocab("beat", "beat", "疲れ切った", "B2")],
                }
            ]
        },
    )

    assert response.status_code == 201, response.text
    beat = _items(db_session)[("word", "beat")]
    assert beat.cefr == "B2"


def test_the_words_of_example_sentences_are_registered_too(
    client: TestClient, db_session: Session
) -> None:
    response = client.post(
        "/api/entries",
        json={
            "type": "phrase",
            "japanese_text": "予約",
            "expressions": [
                {
                    "english_text": "reservation",
                    "formality": "neutral",
                    "source": "ai",
                    "example_sentences": [
                        {
                            "english_sentence": "I made a reservation for two.",
                            "japanese_translation": "2名で予約しました",
                        }
                    ],
                    "vocabulary": [_vocab("made", "make", "（予約を）する", "A1")],
                }
            ],
        },
    )
    expression_id = response.json()["expressions"][0]["id"]

    items = _items(db_session)
    assert {"reservation", "I", "make", "a", "for", "two"} <= {h for _, h in items}
    make = items[("word", "make")]
    assert make.cefr == "A1"
    assert [o.expression_id for o in make.occurrences] == [expression_id]
    # The word in both the phrase and its example is linked once.
    assert len(items[("word", "reservation")].occurrences) == 1


def test_backfill_also_picks_up_example_words_of_phrases_already_split(
    client: TestClient, db_session: Session
) -> None:
    from app.models import ExampleSentence, Expression
    from app.services.vocab_service import backfill_from_entries

    entry = _create(client, "I'm hungry.")
    expression = db_session.get(Expression, entry["expressions"][0]["id"])
    assert expression is not None
    expression.example_sentences.append(
        ExampleSentence(english_sentence="Let's eat lunch.", japanese_translation="昼食べよう")
    )
    db_session.commit()

    assert backfill_from_entries(db_session) == 4  # let, us, eat, lunch

    assert {"let", "eat", "lunch"} <= {h for _, h in _items(db_session)}


def test_several_meanings_of_one_word_in_a_single_save_are_all_kept(
    client: TestClient, db_session: Session
) -> None:
    _create(
        client,
        "beat",
        [_vocab("beat", "beat", "打ち負かす", "A2"), _vocab("beat", "beat", "くたくたの", "B2")],
    )

    beat = _items(db_session)[("word", "beat")]
    assert [m.meaning_ja for m in beat.meanings] == ["打ち負かす", "くたくたの"]
    assert beat.cefr == "A2"
    assert beat.occurrences[0].meaning is not None
    assert beat.occurrences[0].meaning.meaning_ja == "打ち負かす"
