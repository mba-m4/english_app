from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _preflight(origin: str) -> dict[str, str]:
    response = client.options(
        "/api/entries",
        headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
    )
    return dict(response.headers)


def test_cors_allows_local_frontend_origin() -> None:
    headers = _preflight("http://localhost:5173")

    assert headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_cors_rejects_other_origins() -> None:
    headers = _preflight("https://evil.example.com")

    assert "access-control-allow-origin" not in headers
