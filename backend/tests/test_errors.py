from fastapi.testclient import TestClient


def test_validation_error_uses_unified_format(client: TestClient) -> None:
    response = client.post("/api/entries", json={"type": "sentence", "japanese_text": "  "})

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert isinstance(error["message"], str)
    fields = {tuple(e["loc"]) for e in error["details"]["errors"]}
    assert ("body", "type") in fields
    assert ("body", "japanese_text") in fields


def test_unknown_route_uses_unified_format(client: TestClient) -> None:
    response = client.get("/api/does-not-exist")

    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "NOT_FOUND", "message": "Not Found", "details": {}}
    }
