"""Thin async client for the english_app backend's word book API."""

import os
from typing import Any, Literal, NotRequired, TypedDict, cast

import httpx

DEFAULT_API_URL = "http://localhost:8000"

VocabKind = Literal["word", "idiom"]
RecallState = Literal["new", "forgotten", "learning", "remembered"]


class VocabSummary(TypedDict):
    id: int
    kind: VocabKind
    headword: str
    cefr: str | None
    meanings: list[str]


class VocabMeaning(TypedDict):
    id: int
    meaning_ja: str
    part_of_speech: str | None


class VocabContext(TypedDict):
    english_sentence: str
    japanese_translation: str


class VocabDetail(TypedDict):
    id: int
    kind: VocabKind
    headword: str
    cefr: str | None
    meanings: list[VocabMeaning]
    contexts: list[VocabContext]
    recall_state: RecallState


class WordRegistration(TypedDict):
    kind: VocabKind
    headword: str
    meaning_ja: str
    part_of_speech: NotRequired[str | None]
    cefr: NotRequired[str | None]
    example_sentence: NotRequired[str | None]
    example_translation: NotRequired[str | None]


class BackendUnavailableError(Exception):
    """The backend could not be reached at all."""

    def __init__(self, base_url: str) -> None:
        super().__init__(
            f"英単語アプリのサーバー（{base_url}）に接続できません。"
            "Docker でアプリが起動しているか確認してください（docker compose up）。"
        )


class BackendError(Exception):
    """The backend answered with an error."""


def api_base_url() -> str:
    return os.environ.get("ENGLISH_APP_API_URL", DEFAULT_API_URL).rstrip("/")


def normalize_headword(headword: str) -> str:
    """Same normalization as the backend, so a lookup matches what it stores."""
    text = " ".join(headword.replace("’", "'").split())
    return "I" if text.lower() == "i" else text.lower()


def _error_message(response: httpx.Response) -> str:
    try:
        error = response.json()["error"]
        message = str(error["message"])
    except (ValueError, KeyError, TypeError):
        return f"サーバーがエラーを返しました（HTTP {response.status_code}）"
    problems = (error.get("details") or {}).get("errors") or []
    fields = [".".join(str(p) for p in e["loc"] if p != "body") + f": {e['msg']}" for e in problems]
    return f"{message}（{'; '.join(fields)}）" if fields else message


class VocabApi:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    async def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            response = await self._http.request(method, path, **kwargs)
        except httpx.TransportError as exc:
            raise BackendUnavailableError(str(self._http.base_url).rstrip("/")) from exc
        if response.is_error:
            raise BackendError(_error_message(response))
        return response.json()

    async def search(
        self, text: str, *, kind: VocabKind | None = None, limit: int = 20
    ) -> list[VocabSummary]:
        params: dict[str, str | int] = {"query": text, "page_size": limit}
        if kind is not None:
            params["kind"] = kind
        data = await self._request("GET", "/api/vocab", params=params)
        return cast(list[VocabSummary], data["items"])

    async def find(self, kind: VocabKind, headword: str) -> VocabSummary | None:
        """The registered item with exactly this headword, if any."""
        wanted = normalize_headword(headword)
        for item in await self.search(wanted, kind=kind, limit=100):
            if item["headword"] == wanted:
                return item
        return None

    async def detail(self, vocab_id: int) -> VocabDetail:
        return cast(VocabDetail, await self._request("GET", f"/api/vocab/{vocab_id}"))

    async def register(self, registration: WordRegistration) -> VocabDetail:
        body = {k: v for k, v in registration.items() if v is not None}
        return cast(VocabDetail, await self._request("POST", "/api/vocab", json=body))
