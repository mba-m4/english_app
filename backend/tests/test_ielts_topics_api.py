"""IELTS topic vocabulary: words Claude picks per topic, studied like the rest of the word book."""

from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.usefixtures("fixed_today")

WORDS: list[dict[str, Any]] = [
    {
        "kind": "word",
        "headword": "curriculum",
        "meaning_ja": "カリキュラム",
        "part_of_speech": "名詞",
        "cefr": "B2",
        "example_sentence": "Schools should broaden the curriculum to include life skills.",
        "example_translation": "学校は生活力を含むようカリキュラムを広げるべきだ。",
    },
    {
        "kind": "idiom",
        "headword": "tuition fees",
        "meaning_ja": "授業料",
        "cefr": "B2",
        "example_sentence": "Rising tuition fees deter many students.",
        "example_translation": "授業料の上昇は多くの学生を思いとどまらせる。",
    },
]


def _topics(client: TestClient) -> list[dict[str, Any]]:
    response = client.get("/api/ielts/topics")
    assert response.status_code == 200
    return response.json()


def test_the_twelve_topics_are_laid_out_on_first_look(client: TestClient) -> None:
    topics = _topics(client)

    assert len(topics) == 12
    assert topics[0]["name"] == "教育" and topics[0]["english"] == "Education"
    assert topics[0]["count"] == 0
    assert len(_topics(client)) == 12


def test_topics_stay_out_of_the_scenes(client: TestClient) -> None:
    client.post("/api/tags", json={"name": "日常"})
    _topics(client)

    assert [t["name"] for t in client.get("/api/tags").json()] == ["日常"]
    kinds = {t["name"]: t["kind"] for t in client.get("/api/vocab/overview").json()["tags"]}
    assert kinds["日常"] == "scene" and kinds["教育"] == "ielts"


def test_claude_adds_words_to_a_topic_with_their_example(client: TestClient) -> None:
    education = _topics(client)[0]

    added = client.post(f"/api/ielts/topics/{education['id']}/words", json=WORDS)

    assert added.status_code == 201
    assert [w["headword"] for w in added.json()] == ["curriculum", "tuition fees"]
    word = client.get(f"/api/vocab/{added.json()[0]['id']}").json()
    assert [t["name"] for t in word["tags"]] == ["教育"]
    assert word["contexts"][0]["english_sentence"].startswith("Schools should broaden")
    assert word["contexts"][0]["source"] == "mcp"
    topic = _topics(client)[0]
    assert (topic["count"], topic["new_count"]) == (2, 2)
    assert {w["headword"] for w in topic["words"]} == {"curriculum", "tuition fees"}


def test_a_known_word_joins_the_topic_without_a_second_entry(client: TestClient) -> None:
    education = _topics(client)[0]
    environment = _topics(client)[1]
    client.post(f"/api/ielts/topics/{education['id']}/words", json=WORDS[:1])

    client.post(f"/api/ielts/topics/{environment['id']}/words", json=WORDS[:1])

    counts = {t["name"]: t["count"] for t in _topics(client)}
    assert counts["教育"] == 1 and counts["環境"] == 1
    assert client.get("/api/vocab", params={"query": "curriculum"}).json()["total"] == 1


def test_todays_menu_brings_new_topic_words(client: TestClient) -> None:
    education = _topics(client)[0]
    client.post(f"/api/ielts/topics/{education['id']}/words", json=WORDS)

    [item] = [i for i in client.get("/api/today").json()["items"] if i["key"] == "ielts_vocab"]

    assert item["title"] == "IELTS 語彙"
    assert "「教育」の新しい単語 2語" in item["detail"]
    assert item["to"] == f"/study?tag_id={education['id']}"


def test_todays_menu_asks_claude_for_topic_words_while_there_are_none(
    client: TestClient,
) -> None:
    [item] = [i for i in client.get("/api/today").json()["items"] if i["key"] == "ielts_vocab"]

    assert "IELTS の語彙を用意して" in item["hint"]
    assert item["to"] == "/vocab/ielts"


def test_the_topics_are_taken_in_turn_day_by_day(client: TestClient) -> None:
    from app.core.clock import get_today
    from app.main import app

    topics = _topics(client)
    for topic, headword in zip(topics[:2], ("curriculum", "pollution"), strict=True):
        word = {**WORDS[0], "headword": headword}
        client.post(f"/api/ielts/topics/{topic['id']}/words", json=[word])

    names = set()
    for day in (date(2026, 10, 10), date(2026, 10, 11)):
        app.dependency_overrides[get_today] = lambda day=day: day
        [item] = [i for i in client.get("/api/today").json()["items"] if i["key"] == "ielts_vocab"]
        names.add(item["detail"].split("」")[0])

    assert len(names) == 2
