"""In-memory stand-in for the backend's /api/vocab endpoints, served via httpx.MockTransport."""

import json
from typing import Any

import httpx

from english_app_mcp.client import VocabApi, headword_key, normalize_headword


class FakeBackend:
    def __init__(self) -> None:
        self.items: dict[int, dict[str, Any]] = {}
        self.down = False
        # Headwords whose registration answers 422, to exercise failures.
        self.rejects: set[str] = set()
        self.posts: list[dict[str, Any]] = []

    def api(self) -> VocabApi:
        transport = httpx.MockTransport(self.handle)
        return VocabApi(httpx.AsyncClient(transport=transport, base_url="http://backend.test"))

    def add(
        self,
        headword: str,
        meaning_ja: str,
        *,
        kind: str = "word",
        part_of_speech: str | None = None,
        cefr: str | None = None,
        recall_state: str = "new",
        sentence: str | None = None,
    ) -> int:
        vocab_id = len(self.items) + 1
        self.items[vocab_id] = {
            "id": vocab_id,
            "kind": kind,
            "headword": normalize_headword(headword),
            "cefr": cefr,
            "meanings": [{"id": 1, "meaning_ja": meaning_ja, "part_of_speech": part_of_speech}],
            "tags": [],
            "occurrences": [],
            "contexts": (
                [{"english_sentence": sentence, "japanese_translation": "", "source": "chat"}]
                if sentence
                else []
            ),
            "recall_state": recall_state,
        }
        return vocab_id

    def handle(self, request: httpx.Request) -> httpx.Response:
        if self.down:
            raise httpx.ConnectError("Connection refused", request=request)
        path = request.url.path
        if request.method == "GET" and path == "/api/vocab":
            return self._list(request)
        if request.method == "GET" and path.startswith("/api/vocab/"):
            item = self.items.get(int(path.rsplit("/", 1)[1]))
            if item is None:
                return _error(404, "VOCAB_NOT_FOUND", "指定された単語が見つかりません")
            return httpx.Response(200, json=item)
        if request.method == "POST" and path == "/api/vocab":
            return self._register(json.loads(request.content))
        return _error(404, "NOT_FOUND", "Not Found")

    def _list(self, request: httpx.Request) -> httpx.Response:
        query = request.url.params.get("query", "").lower()
        kind = request.url.params.get("kind")
        size = int(request.url.params.get("page_size", "50"))
        hits = [
            item
            for item in reversed(self.items.values())
            if (kind is None or item["kind"] == kind)
            and (
                query.lower() in item["headword"].lower()
                or any(query in m["meaning_ja"].lower() for m in item["meanings"])
            )
        ]
        summaries = [
            {
                "id": i["id"],
                "kind": i["kind"],
                "headword": i["headword"],
                "cefr": i["cefr"],
                "meanings": [m["meaning_ja"] for m in i["meanings"]],
                "occurrence_count": 0,
                "tags": [],
            }
            for i in hits[:size]
        ]
        body = {"items": summaries, "total": len(hits), "page": 1, "page_size": size}
        return httpx.Response(200, json=body)

    def _register(self, body: dict[str, Any]) -> httpx.Response:
        self.posts.append(body)
        if body["headword"] in self.rejects:
            return _error(422, "VALIDATION_ERROR", "リクエストの形式が正しくありません")
        headword = normalize_headword(body["headword"])
        item = next(
            (
                i
                for i in self.items.values()
                if i["kind"] == body["kind"]
                and headword_key(i["headword"]) == headword_key(headword)
            ),
            None,
        )
        if item is None:
            vocab_id = self.add(
                headword,
                body["meaning_ja"],
                kind=body["kind"],
                part_of_speech=body.get("part_of_speech"),
                cefr=body.get("cefr"),
            )
            item = self.items[vocab_id]
        else:
            if all(m["meaning_ja"] != body["meaning_ja"] for m in item["meanings"]):
                item["meanings"].append(
                    {
                        "id": len(item["meanings"]) + 1,
                        "meaning_ja": body["meaning_ja"],
                        "part_of_speech": body.get("part_of_speech"),
                    }
                )
            if item["cefr"] is None:
                item["cefr"] = body.get("cefr")
        sentence = (body.get("example_sentence") or "").strip()
        if sentence and all(c["english_sentence"] != sentence for c in item["contexts"]):
            item["contexts"].append(
                {
                    "english_sentence": sentence,
                    "japanese_translation": body.get("example_translation") or "",
                    "source": "mcp",
                }
            )
        return httpx.Response(201, json=item)


def _error(status: int, code: str, message: str) -> httpx.Response:
    return httpx.Response(status, json={"error": {"code": code, "message": message}})
