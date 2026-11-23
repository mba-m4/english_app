from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.services.ai_service import EXPRESSIONS_SCHEMA, WORD_SCHEMA
from app.services.chat_service import WORD_SCHEMA as CHAT_WORD_SCHEMA
from app.services.parts_of_speech import PARTS_OF_SPEECH, to_japanese


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("noun", "名詞"),
        ("Verb", "動詞"),
        ("transitive verb", "動詞"),
        ("be動詞", "動詞"),
        ("adjective", "形容詞"),
        ("adverb", "副詞"),
        ("pronoun", "代名詞"),
        ("preposition", "前置詞"),
        ("conjunction", "接続詞"),
        ("modal verb", "助動詞"),
        ("article", "冠詞"),
        ("determiner", "限定詞"),
        ("number", "数詞"),
        ("exclamation", "間投詞"),
        ("interjection", "間投詞"),
        ("phrasal verb (intransitive)", "句動詞"),
        ("phrasal verb", "句動詞"),
        ("phrase", "熟語"),
        ("idiom", "熟語"),
        ("副詞句", "熟語"),
        ("名詞", "名詞"),
        ("", None),
        (None, None),
    ],
)
def test_labels_become_one_japanese_set(given: str | None, expected: str | None) -> None:
    assert to_japanese(given) == expected


def test_an_unknown_label_is_kept_as_written() -> None:
    assert to_japanese(" 接頭辞 ") == "接頭辞"


def _pos_schemas() -> list[dict[str, Any]]:
    vocab = EXPRESSIONS_SCHEMA["properties"]["expressions"]["items"]["properties"]["vocabulary"]
    meanings = WORD_SCHEMA["properties"]["meanings"]["items"]["properties"]
    return [
        vocab["items"]["properties"]["part_of_speech"],
        meanings["part_of_speech"],
        CHAT_WORD_SCHEMA["properties"]["part_of_speech"],
    ]


def test_the_ai_picks_from_the_japanese_set() -> None:
    for schema in _pos_schemas():
        assert schema["enum"] == list(PARTS_OF_SPEECH)


def test_saved_meanings_use_the_japanese_set(client: TestClient) -> None:
    word = client.post(
        "/api/vocab",
        json={
            "kind": "idiom",
            "headword": "freak out",
            "meaning_ja": "パニックになる",
            "part_of_speech": "phrasal verb (intransitive)",
        },
    ).json()

    assert word["meanings"][0]["part_of_speech"] == "句動詞"
