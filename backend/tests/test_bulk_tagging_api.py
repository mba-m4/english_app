from fastapi.testclient import TestClient

from tests.test_tags_api import _entry_with_tags


def _tag(client: TestClient, name: str) -> int:
    tag_id: int = client.post("/api/tags", json={"name": name}).json()["id"]
    return tag_id


def _tag_names(client: TestClient, entry_id: int) -> list[str]:
    return [t["name"] for t in client.get(f"/api/entries/{entry_id}").json()["tags"]]


def test_add_tag_to_several_entries_keeps_their_other_tags(client: TestClient) -> None:
    work = _tag(client, "仕事")
    feeling = _tag(client, "感情")
    tired = _entry_with_tags(client, "疲れた", [feeling])
    meeting = _entry_with_tags(client, "会議だるい", [])
    untouched = _entry_with_tags(client, "おなかすいた", [])

    response = client.post(f"/api/tags/{work}/entries", json={"entry_ids": [tired, meeting]})

    assert response.status_code == 200
    assert response.json() == {
        "id": work,
        "name": "仕事",
        "color": "#2F6E58",
        "kind": "scene",
        "entry_count": 2,
        "vocab_count": 0,
    }
    assert _tag_names(client, tired) == ["仕事", "感情"]
    assert _tag_names(client, meeting) == ["仕事"]
    assert _tag_names(client, untouched) == []


def test_adding_a_tag_an_entry_already_has_is_a_no_op(client: TestClient) -> None:
    work = _tag(client, "仕事")
    tired = _entry_with_tags(client, "疲れた", [work])

    response = client.post(f"/api/tags/{work}/entries", json={"entry_ids": [tired, tired]})

    assert response.status_code == 200
    assert response.json()["entry_count"] == 1
    assert _tag_names(client, tired) == ["仕事"]


def test_remove_tag_from_several_entries(client: TestClient) -> None:
    work = _tag(client, "仕事")
    feeling = _tag(client, "感情")
    tired = _entry_with_tags(client, "疲れた", [work, feeling])
    meeting = _entry_with_tags(client, "会議だるい", [work])
    kept = _entry_with_tags(client, "残業", [work])
    untagged = _entry_with_tags(client, "おなかすいた", [])

    response = client.post(
        f"/api/tags/{work}/entries/remove", json={"entry_ids": [tired, meeting, untagged]}
    )

    assert response.status_code == 200
    assert response.json()["entry_count"] == 1
    assert _tag_names(client, tired) == ["感情"]
    assert _tag_names(client, meeting) == []
    assert _tag_names(client, kept) == ["仕事"]


def test_bulk_tagging_with_a_missing_entry_changes_nothing(client: TestClient) -> None:
    work = _tag(client, "仕事")
    tired = _entry_with_tags(client, "疲れた", [])

    for path in ("entries", "entries/remove"):
        response = client.post(f"/api/tags/{work}/{path}", json={"entry_ids": [tired, 998, 999]})
        assert response.status_code == 404, path
        error = response.json()["error"]
        assert error["code"] == "ENTRY_NOT_FOUND"
        assert error["details"]["entry_ids"] == [998, 999]
    assert _tag_names(client, tired) == []


def test_bulk_tagging_a_missing_tag_returns_tag_not_found(client: TestClient) -> None:
    tired = _entry_with_tags(client, "疲れた", [])

    for path in ("entries", "entries/remove"):
        response = client.post(f"/api/tags/999/{path}", json={"entry_ids": [tired]})
        assert response.status_code == 404, path
        assert response.json()["error"]["code"] == "TAG_NOT_FOUND"


def test_bulk_tagging_requires_at_least_one_entry(client: TestClient) -> None:
    work = _tag(client, "仕事")

    for path in ("entries", "entries/remove"):
        payloads: list[dict[str, list[int]]] = [{"entry_ids": []}, {}]
        for payload in payloads:
            assert client.post(f"/api/tags/{work}/{path}", json=payload).status_code == 422
