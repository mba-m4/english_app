import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from english_app_mcp.client import (
    BackendError,
    BackendUnavailableError,
    VocabApi,
    api_base_url,
    headword_key,
    normalize_headword,
)

Handler = Callable[[httpx.Request], httpx.Response]


def make_api(handler: Handler) -> VocabApi:
    http = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://backend.test")
    return VocabApi(http)


def summary(
    id: int, headword: str, kind: str = "word", meanings: list[str] | None = None
) -> dict[str, Any]:
    return {
        "id": id,
        "kind": kind,
        "headword": headword,
        "cefr": "A2",
        "meanings": meanings or ["疲れた"],
        "occurrence_count": 0,
        "tags": [],
    }


def detail(id: int, headword: str) -> dict[str, Any]:
    return {
        "id": id,
        "kind": "word",
        "headword": headword,
        "cefr": "A2",
        "meanings": [{"id": 1, "meaning_ja": "疲れた", "part_of_speech": "形容詞"}],
        "tags": [],
        "occurrences": [],
        "contexts": [],
        "recall_state": "new",
    }


def page(items: list[dict[str, Any]]) -> dict[str, Any]:
    return {"items": items, "total": len(items), "page": 1, "page_size": 50}


def test_base_url_defaults_to_local_backend(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ENGLISH_APP_API_URL", raising=False)
    assert api_base_url() == "http://localhost:8000"


def test_base_url_comes_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENGLISH_APP_API_URL", "http://example.test:9000/")
    assert api_base_url() == "http://example.test:9000"


def test_headwords_are_tidied_but_keep_their_capitals_like_the_backend() -> None:
    assert normalize_headword("  Rhodes   Scholar ") == "Rhodes Scholar"
    assert normalize_headword("don’t") == "don't"
    assert normalize_headword("i") == "I"


def test_headwords_are_the_same_word_regardless_of_capitals() -> None:
    assert headword_key("  Give   UP ") == "give up"
    assert headword_key("Rhodes Scholar") == headword_key("rhodes scholar")


async def test_search_sends_the_text_as_query() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=page([summary(1, "tired")]))

    items = await make_api(handler).search("tired", limit=10)

    assert [i["headword"] for i in items] == ["tired"]
    assert seen[0].url.path == "/api/vocab"
    assert seen[0].url.params["query"] == "tired"
    assert seen[0].url.params["page_size"] == "10"


async def test_find_returns_only_an_exact_headword_of_the_same_kind() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=page([summary(2, "tiredness"), summary(1, "tired")]))

    found = await make_api(handler).find("word", "Tired")

    assert found is not None and found["id"] == 1
    assert seen[0].url.params["kind"] == "word"
    assert seen[0].url.params["query"] == "tired"


async def test_find_looks_past_the_first_page() -> None:
    # A short headword like "go" also matches many longer words ("good", "ago", ...).
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.params["page"] == "1":
            items = [summary(i, f"go{i}") for i in range(100, 200)]
            return httpx.Response(200, json={"items": items, "total": 101, "page": 1})
        return httpx.Response(200, json={"items": [summary(1, "go")], "total": 101, "page": 2})

    found = await make_api(handler).find("word", "go")
    assert found is not None and found["id"] == 1


async def test_find_returns_none_when_missing() -> None:
    api = make_api(lambda _: httpx.Response(200, json=page([summary(2, "tiredness")])))
    assert await api.find("word", "tired") is None


async def test_detail_gets_one_word() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/vocab/7"
        return httpx.Response(200, json=detail(7, "tired"))

    item = await make_api(handler).detail(7)
    assert item["recall_state"] == "new"


async def test_register_posts_the_word_without_empty_fields() -> None:
    bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST" and request.url.path == "/api/vocab"
        bodies.append(json.loads(request.content))
        return httpx.Response(201, json=detail(3, "tired"))

    item = await make_api(handler).register(
        {"kind": "word", "headword": "tired", "meaning_ja": "疲れた", "cefr": None}
    )

    assert item["id"] == 3
    assert bodies == [{"kind": "word", "headword": "tired", "meaning_ja": "疲れた"}]


async def test_connection_failure_raises_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    with pytest.raises(BackendUnavailableError) as exc:
        await make_api(handler).search("tired")
    assert "接続できません" in str(exc.value)


async def test_timeout_raises_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(BackendUnavailableError):
        await make_api(handler).search("tired")


async def test_app_error_message_is_passed_on() -> None:
    body = {"error": {"code": "VOCAB_NOT_FOUND", "message": "指定された単語が見つかりません"}}
    api = make_api(lambda _: httpx.Response(404, json=body))

    with pytest.raises(BackendError) as exc:
        await api.detail(99)
    assert "指定された単語が見つかりません" in str(exc.value)


async def test_validation_error_names_the_bad_fields() -> None:
    body = {
        "error": {
            "code": "VALIDATION_ERROR",
            "message": "リクエストの形式が正しくありません",
            "details": {
                "errors": [{"loc": ["body", "cefr"], "msg": "Input should be 'A1'", "type": "x"}]
            },
        }
    }
    api = make_api(lambda _: httpx.Response(422, json=body))

    with pytest.raises(BackendError) as exc:
        await api.register({"kind": "word", "headword": "x", "meaning_ja": "x", "cefr": "Z9"})
    assert "リクエストの形式が正しくありません" in str(exc.value)
    assert "cefr" in str(exc.value)


async def test_non_json_error_still_gives_a_message() -> None:
    api = make_api(lambda _: httpx.Response(502, text="Bad Gateway"))

    with pytest.raises(BackendError) as exc:
        await api.search("tired")
    assert "502" in str(exc.value)
