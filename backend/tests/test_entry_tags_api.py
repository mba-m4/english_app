from typing import Any

from fastapi.testclient import TestClient


def _tag(client: TestClient, name: str) -> int:
    tag_id: int = client.post("/api/tags", json={"name": name}).json()["id"]
    return tag_id


def _entry(japanese_text: str = "疲れた", **extra: Any) -> dict[str, Any]:
    return {
        "type": "phrase",
        "japanese_text": japanese_text,
        "expressions": [{"english_text": "I'm tired.", "formality": "neutral", "source": "ai"}],
        **extra,
    }


def test_create_entry_with_tags_returns_them_sorted_by_name(client: TestClient) -> None:
    work, feeling = _tag(client, "職場"), _tag(client, "感情")

    response = client.post("/api/entries", json=_entry(tag_ids=[work, feeling]))

    assert response.status_code == 201
    tags = response.json()["tags"]
    assert [t["name"] for t in tags] == sorted(["職場", "感情"])
    assert set(tags[0]) == {"id", "name", "color", "kind"}
    detail = client.get(f"/api/entries/{response.json()['id']}").json()
    assert detail["tags"] == tags


def test_create_entry_without_tags_has_empty_tags(client: TestClient) -> None:
    body = client.post("/api/entries", json=_entry()).json()

    assert body["tags"] == []


def test_create_entry_with_unknown_tag_returns_tag_not_found(client: TestClient) -> None:
    known = _tag(client, "感情")

    response = client.post("/api/entries", json=_entry(tag_ids=[known, 999]))

    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "TAG_NOT_FOUND"
    assert error["details"]["tag_ids"] == [999]
    assert client.get("/api/entries").json()["total"] == 0


def test_patch_entry_replaces_tags_only_when_given(client: TestClient) -> None:
    feeling, slang = _tag(client, "感情"), _tag(client, "口語")
    entry_id = client.post("/api/entries", json=_entry(tag_ids=[feeling])).json()["id"]

    kept = client.patch(f"/api/entries/{entry_id}", json={"note": "メモ"}).json()
    replaced = client.patch(f"/api/entries/{entry_id}", json={"tag_ids": [slang]}).json()
    cleared = client.patch(f"/api/entries/{entry_id}", json={"tag_ids": []}).json()

    assert [t["id"] for t in kept["tags"]] == [feeling]
    assert [t["id"] for t in replaced["tags"]] == [slang]
    assert cleared["tags"] == []


def test_patch_entry_rejects_null_tags_and_unknown_tags(client: TestClient) -> None:
    entry_id = client.post("/api/entries", json=_entry()).json()["id"]

    assert client.patch(f"/api/entries/{entry_id}", json={"tag_ids": None}).status_code == 422
    response = client.patch(f"/api/entries/{entry_id}", json={"tag_ids": [999]})
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "TAG_NOT_FOUND"


def test_list_entries_includes_tags(client: TestClient) -> None:
    feeling = _tag(client, "感情")
    client.post("/api/entries", json=_entry(tag_ids=[feeling]))

    item = client.get("/api/entries").json()["items"][0]

    assert [t["name"] for t in item["tags"]] == ["感情"]


def test_list_entries_filters_by_tag(client: TestClient) -> None:
    feeling, work = _tag(client, "感情"), _tag(client, "職場")
    client.post("/api/entries", json=_entry("むかつく", tag_ids=[feeling]))
    client.post("/api/entries", json=_entry("会議だるい", tag_ids=[feeling, work]))
    client.post("/api/entries", json=_entry("疲れた"))

    body = client.get("/api/entries", params={"tag_id": work}).json()

    assert body["total"] == 1
    assert [i["japanese_text"] for i in body["items"]] == ["会議だるい"]


def test_list_entries_combines_tag_filter_with_search(client: TestClient) -> None:
    feeling = _tag(client, "感情")
    client.post("/api/entries", json=_entry("むかつく", tag_ids=[feeling]))
    client.post("/api/entries", json=_entry("イライラする", tag_ids=[feeling]))

    body = client.get("/api/entries", params={"tag_id": feeling, "query": "イライラ"}).json()

    assert [i["japanese_text"] for i in body["items"]] == ["イライラする"]
