from fastapi.testclient import TestClient


def test_create_tag_returns_it_with_default_color(client: TestClient) -> None:
    response = client.post("/api/tags", json={"name": " 感情 "})

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "感情"
    assert body["color"] == "#2F6E58"
    assert isinstance(body["id"], int)


def test_create_tag_accepts_a_hex_color(client: TestClient) -> None:
    body = client.post("/api/tags", json={"name": "口語", "color": "#AA3300"}).json()

    assert body["color"] == "#AA3300"


def test_create_tag_rejects_blank_name_and_bad_color(client: TestClient) -> None:
    for payload in ({"name": " "}, {"name": "x", "color": "red"}):
        response = client.post("/api/tags", json=payload)
        assert response.status_code == 422, payload


def test_create_duplicate_tag_returns_conflict_with_existing_id(client: TestClient) -> None:
    existing = client.post("/api/tags", json={"name": "感情"}).json()

    response = client.post("/api/tags", json={"name": "感情"})

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "TAG_ALREADY_EXISTS"
    assert error["details"]["tag_id"] == existing["id"]


def test_list_tags_sorted_by_name(client: TestClient) -> None:
    for name in ("職場", "感情", "口語"):
        client.post("/api/tags", json={"name": name})

    response = client.get("/api/tags")

    assert response.status_code == 200
    assert [t["name"] for t in response.json()] == sorted(["職場", "感情", "口語"])
