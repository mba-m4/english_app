"""Thin async client for the english_app backend's word book API."""

import os
from typing import Any, Literal, NotRequired, TypedDict, cast

import httpx

DEFAULT_API_URL = "http://localhost:8000"
FIND_PAGE_SIZE = 100  # the backend's maximum page size
FIND_MAX_PAGES = 20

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
    id: int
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


class PendingWord(TypedDict):
    id: int
    headword: str
    kind: VocabKind
    cefr: str | None
    meanings: list[str]
    example: str | None
    look_alikes: list[str]


class PendingExplanations(TypedDict):
    words: list[PendingWord]
    remaining: int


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
    """The headword as the backend stores it: spacing and quotes tidied, capitals kept
    (Rhodes Scholar, ATAR)."""
    text = " ".join(headword.replace("’", "'").split())
    return "I" if text.lower() == "i" else text


def headword_key(headword: str) -> str:
    """What makes two headwords the same word, as in the backend: capitals don't count."""
    return normalize_headword(headword).lower()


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
        return None if response.status_code == 204 else response.json()

    async def _page(
        self, text: str, kind: VocabKind | None, page: int, size: int
    ) -> tuple[list[VocabSummary], int]:
        params: dict[str, str | int] = {"query": text, "page": page, "page_size": size}
        if kind is not None:
            params["kind"] = kind
        data = await self._request("GET", "/api/vocab", params=params)
        return cast(list[VocabSummary], data["items"]), int(data["total"])

    async def search(
        self, text: str, *, kind: VocabKind | None = None, limit: int = 20
    ) -> list[VocabSummary]:
        """Words whose headword or Japanese meaning contains the text, newest first."""
        items, _ = await self._page(text, kind, 1, limit)
        return items

    async def find(self, kind: VocabKind, headword: str) -> VocabSummary | None:
        """The registered item with exactly this headword, if any.

        The backend only has a substring search, so walk its pages for the exact match.
        """
        wanted = headword_key(headword)
        page = 1
        while page <= FIND_MAX_PAGES:
            items, total = await self._page(wanted, kind, page, FIND_PAGE_SIZE)
            for item in items:
                if headword_key(item["headword"]) == wanted:
                    return item
            if not items or page * FIND_PAGE_SIZE >= total:
                return None
            page += 1
        return None

    async def detail(self, vocab_id: int) -> VocabDetail:
        return cast(VocabDetail, await self._request("GET", f"/api/vocab/{vocab_id}"))

    async def update(self, vocab_id: int, changes: dict[str, Any]) -> VocabDetail:
        """Fix the headword, kind or CEFR level of a word."""
        path = f"/api/vocab/{vocab_id}"
        return cast(VocabDetail, await self._request("PATCH", path, json=changes))

    async def update_meaning(
        self, vocab_id: int, meaning_id: int, changes: dict[str, Any]
    ) -> VocabDetail:
        path = f"/api/vocab/{vocab_id}/meanings/{meaning_id}"
        return cast(VocabDetail, await self._request("PATCH", path, json=changes))

    async def delete_meaning(self, vocab_id: int, meaning_id: int) -> None:
        await self._request("DELETE", f"/api/vocab/{vocab_id}/meanings/{meaning_id}")

    async def update_context(
        self, vocab_id: int, context_id: int, changes: dict[str, Any]
    ) -> VocabDetail:
        path = f"/api/vocab/{vocab_id}/contexts/{context_id}"
        return cast(VocabDetail, await self._request("PATCH", path, json=changes))

    async def delete_context(self, vocab_id: int, context_id: int) -> None:
        await self._request("DELETE", f"/api/vocab/{vocab_id}/contexts/{context_id}")

    async def delete(self, vocab_id: int) -> None:
        await self._request("DELETE", f"/api/vocab/{vocab_id}")

    async def register(self, registration: WordRegistration) -> VocabDetail:
        body = {k: v for k, v in registration.items() if v is not None}
        return cast(VocabDetail, await self._request("POST", "/api/vocab", json=body))

    async def pending_explanations(self, limit: int) -> PendingExplanations:
        """Words with no explanation yet, and how many are waiting in all."""
        data = await self._request(
            "GET", "/api/vocab/explanations/pending", params={"limit": limit}
        )
        return cast(PendingExplanations, data)

    async def save_explanation(self, vocab_id: int, explanation: dict[str, Any]) -> None:
        await self._request("PUT", f"/api/vocab/{vocab_id}/explanation", json=explanation)

    async def create_diary(self, diary: dict[str, Any]) -> dict[str, Any]:
        return cast(dict[str, Any], await self._request("POST", "/api/diaries", json=diary))

    async def diaries(self) -> list[dict[str, Any]]:
        return cast(list[dict[str, Any]], await self._request("GET", "/api/diaries"))

    async def diary(self, diary_id: int) -> dict[str, Any]:
        return cast(dict[str, Any], await self._request("GET", f"/api/diaries/{diary_id}"))

    async def update_diary(self, diary_id: int, changes: dict[str, Any]) -> dict[str, Any]:
        path = f"/api/diaries/{diary_id}"
        return cast(dict[str, Any], await self._request("PATCH", path, json=changes))

    async def syllabus(self, course: str) -> dict[str, Any]:
        return cast(dict[str, Any], await self._request("GET", f"/api/curriculum/courses/{course}"))

    async def lessons(
        self, course: str, *, written: bool | None, limit: int
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"course": course, "limit": limit}
        if written is not None:
            params["written"] = "true" if written else "false"
        return cast(
            list[dict[str, Any]],
            await self._request("GET", "/api/curriculum/lessons", params=params),
        )

    async def lesson(self, lesson_id: int) -> dict[str, Any]:
        path = f"/api/curriculum/lessons/{lesson_id}"
        return cast(dict[str, Any], await self._request("GET", path))

    async def update_lesson(self, lesson_id: int, changes: dict[str, Any]) -> dict[str, Any]:
        path = f"/api/curriculum/lessons/{lesson_id}"
        return cast(dict[str, Any], await self._request("PATCH", path, json=changes))

    async def add_lesson(self, chapter_id: int, lesson: dict[str, Any]) -> dict[str, Any]:
        path = f"/api/curriculum/chapters/{chapter_id}/lessons"
        return cast(dict[str, Any], await self._request("POST", path, json=lesson))

    async def move_lesson(self, lesson_id: int, move: dict[str, Any]) -> dict[str, Any]:
        path = f"/api/curriculum/lessons/{lesson_id}/move"
        return cast(dict[str, Any], await self._request("POST", path, json=move))

    async def delete_lesson(self, lesson_id: int) -> None:
        await self._request("DELETE", f"/api/curriculum/lessons/{lesson_id}")

    async def add_lesson_note(self, lesson_id: int, note: dict[str, str]) -> dict[str, Any]:
        path = f"/api/curriculum/lessons/{lesson_id}/notes"
        return cast(dict[str, Any], await self._request("POST", path, json=note))

    async def exercises(self, lesson_id: int) -> list[dict[str, Any]]:
        path = f"/api/curriculum/lessons/{lesson_id}/exercises"
        return cast(
            list[dict[str, Any]],
            await self._request("GET", path, params={"with_answers": "true"}),
        )

    async def add_exercises(
        self, lesson_id: int, exercises: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        path = f"/api/curriculum/lessons/{lesson_id}/exercises"
        return cast(list[dict[str, Any]], await self._request("POST", path, json=exercises))

    async def update_exercise(self, exercise_id: int, changes: dict[str, Any]) -> dict[str, Any]:
        path = f"/api/curriculum/exercises/{exercise_id}"
        return cast(dict[str, Any], await self._request("PATCH", path, json=changes))

    async def delete_exercise(self, exercise_id: int) -> None:
        await self._request("DELETE", f"/api/curriculum/exercises/{exercise_id}")

    async def weak_points(self) -> list[dict[str, Any]]:
        return cast(list[dict[str, Any]], await self._request("GET", "/api/curriculum/weak-points"))

    async def today(self) -> dict[str, Any]:
        return cast(dict[str, Any], await self._request("GET", "/api/today"))

    async def save_review(self, summary: str, focus: str) -> dict[str, Any]:
        body = {"summary": summary, "focus": focus}
        return cast(dict[str, Any], await self._request("POST", "/api/reviews", json=body))

    async def reviews(self, limit: int) -> list[dict[str, Any]]:
        params = {"limit": limit}
        return cast(list[dict[str, Any]], await self._request("GET", "/api/reviews", params=params))

    async def topics(self) -> list[dict[str, Any]]:
        return cast(list[dict[str, Any]], await self._request("GET", "/api/ielts/topics"))

    async def add_topic_words(
        self, topic_id: int, words: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        path = f"/api/ielts/topics/{topic_id}/words"
        return cast(list[dict[str, Any]], await self._request("POST", path, json=words))

    async def writing_prompts(self, part: str | None) -> list[dict[str, Any]]:
        params = {"part": part} if part else {}
        return cast(
            list[dict[str, Any]], await self._request("GET", "/api/ielts/prompts", params=params)
        )

    async def add_writing_prompts(self, prompts: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return cast(
            list[dict[str, Any]], await self._request("POST", "/api/ielts/prompts", json=prompts)
        )

    async def essays(self, status: str | None) -> list[dict[str, Any]]:
        params = {"status": status} if status else {}
        return cast(
            list[dict[str, Any]], await self._request("GET", "/api/ielts/essays", params=params)
        )

    async def essay(self, essay_id: int) -> dict[str, Any]:
        return cast(dict[str, Any], await self._request("GET", f"/api/ielts/essays/{essay_id}"))

    async def grade_essay(self, essay_id: int, feedback: dict[str, Any]) -> dict[str, Any]:
        path = f"/api/ielts/essays/{essay_id}/feedback"
        return cast(dict[str, Any], await self._request("PUT", path, json=feedback))

    async def delete_diary(self, diary_id: int) -> None:
        await self._request("DELETE", f"/api/diaries/{diary_id}")
