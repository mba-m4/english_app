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
        self.diaries: dict[int, dict[str, Any]] = {}
        self.lessons: dict[int, dict[str, Any]] = {}
        self.prompts: dict[int, dict[str, Any]] = {}
        self.essays: dict[int, dict[str, Any]] = {}
        self._lesson_ids = 0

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
                [
                    {
                        "id": 1,
                        "english_sentence": sentence,
                        "japanese_translation": "",
                        "source": "chat",
                    }
                ]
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
        if path.startswith("/api/diaries"):
            return self._diary(request)
        if path.startswith("/api/ielts/"):
            return self._ielts(request)
        if request.method == "GET" and path == "/api/vocab":
            return self._list(request)
        if request.method == "GET" and path == "/api/vocab/explanations/pending":
            return self._pending(request)
        if request.method == "PUT" and path.endswith("/explanation"):
            return self._explain(request)
        if request.method == "GET" and path.startswith("/api/vocab/"):
            item = self.items.get(int(path.rsplit("/", 1)[1]))
            if item is None:
                return _error(404, "VOCAB_NOT_FOUND", "指定された単語が見つかりません")
            return httpx.Response(200, json=item)
        if request.method == "POST" and path == "/api/vocab":
            return self._register(json.loads(request.content))
        if path.startswith("/api/vocab/") and request.method in ("PATCH", "DELETE"):
            return self._edit(request)
        return _error(404, "NOT_FOUND", "Not Found")

    def add_essay(self, text: str, *, prompt: str = "Task", part: str = "writing_task2") -> int:
        essay_id = len(self.essays) + 1
        self.essays[essay_id] = {
            "id": essay_id,
            "part": part,
            "prompt_id": None,
            "prompt": prompt,
            "text": text,
            "word_count": len(text.split()),
            "seconds_spent": 1800,
            "submitted_at": "2026-12-19T10:00:00",
            "graded_at": None,
            "feedback": None,
            "words": [],
        }
        return essay_id

    def _ielts(self, request: httpx.Request) -> httpx.Response:
        kind, *rest = request.url.path.split("/")[3:]
        method = request.method
        if kind == "lessons":
            if not rest:
                if method == "GET":
                    part = request.url.params.get("part")
                    lessons = [
                        {k: v for k, v in lesson.items() if k != "body"}
                        for lesson in self.lessons.values()
                        if part is None or lesson["part"] == part
                    ]
                    return httpx.Response(200, json=lessons)
                self._lesson_ids += 1
                lesson = {
                    "id": self._lesson_ids,
                    "updated_at": "2026-12-19T10:00:00",
                    **json.loads(request.content),
                }
                self.lessons[lesson["id"]] = lesson
                return httpx.Response(201, json=lesson)
            lesson = self.lessons.get(int(rest[0]))
            if lesson is None:
                return _error(404, "IELTS_NOT_FOUND", "指定された講義が見つかりません")
            if method == "DELETE":
                del self.lessons[lesson["id"]]
                return httpx.Response(204)
            if method == "PATCH":
                lesson.update(json.loads(request.content))
            return httpx.Response(200, json=lesson)
        if kind == "prompts":
            if method == "GET":
                part = request.url.params.get("part")
                prompts = [p for p in self.prompts.values() if part is None or p["part"] == part]
                return httpx.Response(200, json=list(reversed(prompts)))
            added = []
            for body in json.loads(request.content):
                prompt_id = len(self.prompts) + 1
                self.prompts[prompt_id] = {"id": prompt_id, "essay_count": 0, **body}
                added.append(self.prompts[prompt_id])
            return httpx.Response(201, json=added)
        if not rest:
            status = request.url.params.get("status")
            summaries = [
                {
                    "id": e["id"],
                    "part": e["part"],
                    "prompt": e["prompt"],
                    "word_count": e["word_count"],
                    "submitted_at": e["submitted_at"],
                    "overall_band": e["feedback"]["overall_band"] if e["feedback"] else None,
                }
                for e in reversed(self.essays.values())
                if status is None or (e["feedback"] is None) == (status == "submitted")
            ]
            return httpx.Response(200, json=summaries)
        essay = self.essays.get(int(rest[0]))
        if essay is None:
            return _error(404, "IELTS_NOT_FOUND", "指定されたエッセイが見つかりません")
        if method == "PUT":
            body = json.loads(request.content)
            words = body.pop("words", [])
            bands = [s["band"] for s in body["scores"].values()]
            essay["feedback"] = {
                "model_translation": "",
                "comment": "",
                **body,
                "overall_band": int(sum(bands) / len(bands) * 2 + 0.5) / 2,
                "corrections": [
                    {"id": i + 1, **c} for i, c in enumerate(body.get("corrections", []))
                ],
                "model_notes": [
                    {"id": i + 1, "corrected": "", **n}
                    for i, n in enumerate(body.get("model_notes", []))
                ],
            }
            essay["words"] = [
                {
                    "vocab_id": i + 1,
                    "role": w["role"],
                    "kind": w.get("kind", "word"),
                    "headword": w["headword"],
                    "meaning_ja": w["meaning_ja"],
                    "cefr": w.get("cefr"),
                    "ipa": None,
                }
                for i, w in enumerate(words)
            ]
        return httpx.Response(200, json=essay)

    def _diary(self, request: httpx.Request) -> httpx.Response:
        parts = request.url.path.split("/")[3:]
        if not parts:
            if request.method == "GET":
                summaries = [
                    {
                        "id": d["id"],
                        "written_on": d["written_on"],
                        "excerpt": d["corrected_text"][:80],
                        "overall_band": d["overall_band"],
                        "word_count": len(d["words"]),
                        "correction_count": len(d["corrections"]),
                    }
                    for d in reversed(self.diaries.values())
                ]
                return httpx.Response(200, json=summaries)
            body = json.loads(request.content)
            diary_id = len(self.diaries) + 1
            self.diaries[diary_id] = self._diary_read(diary_id, body)
            return httpx.Response(201, json=self.diaries[diary_id])
        diary = self.diaries.get(int(parts[0]))
        if diary is None:
            return _error(404, "DIARY_NOT_FOUND", "指定された日記が見つかりません")
        if request.method == "DELETE":
            del self.diaries[diary["id"]]
            return httpx.Response(204)
        if request.method == "PATCH":
            body = {**diary, **json.loads(request.content)}
            diary = self.diaries[diary["id"]] = self._diary_read(diary["id"], body)
        return httpx.Response(200, json=diary)

    @staticmethod
    def _diary_read(diary_id: int, body: dict[str, Any]) -> dict[str, Any]:
        bands = [s["band"] for s in body["scores"].values()]
        return {
            "id": diary_id,
            "written_on": body.get("written_on") or "2026-12-07",
            "original_text": body["original_text"],
            "corrected_text": body["corrected_text"],
            "model_text": body["model_text"],
            "model_translation": body.get("model_translation", ""),
            "comment": body.get("comment", ""),
            "scores": body["scores"],
            "overall_band": int(sum(bands) / len(bands) * 2 + 0.5) / 2,
            "corrections": [{"id": i + 1, **c} for i, c in enumerate(body.get("corrections", []))],
            "model_notes": [
                {"id": i + 1, "corrected": "", **n}
                for i, n in enumerate(body.get("model_notes", []))
            ],
            "words": [
                {
                    "vocab_id": w.get("vocab_id", i + 1),
                    "role": w["role"],
                    "kind": w.get("kind", "word"),
                    "headword": w["headword"],
                    "meaning_ja": w["meaning_ja"],
                    "cefr": w.get("cefr"),
                    "ipa": None,
                }
                for i, w in enumerate(body.get("words", []))
            ],
        }

    def _waiting(self) -> list[dict[str, Any]]:
        return [i for i in self.items.values() if i.get("explanation") is None]

    def _pending(self, request: httpx.Request) -> httpx.Response:
        limit = int(request.url.params.get("limit", "20"))
        words = [
            {
                "id": i["id"],
                "headword": i["headword"],
                "kind": i["kind"],
                "cefr": i["cefr"],
                "meanings": [
                    f"{m['part_of_speech']}: {m['meaning_ja']}"
                    if m["part_of_speech"]
                    else m["meaning_ja"]
                    for m in i["meanings"]
                ],
                "example": i["contexts"][0]["english_sentence"] if i["contexts"] else None,
                "look_alikes": i.get("look_alikes", []),
            }
            for i in self._waiting()[:limit]
        ]
        return httpx.Response(200, json={"words": words, "remaining": len(self._waiting())})

    def _explain(self, request: httpx.Request) -> httpx.Response:
        item = self.items.get(int(request.url.path.split("/")[3]))
        if item is None:
            return _error(404, "VOCAB_NOT_FOUND", "指定された単語が見つかりません")
        item["explanation"] = json.loads(request.content)
        return httpx.Response(200, json={**item["explanation"], "cached": True})

    def _edit(self, request: httpx.Request) -> httpx.Response:
        parts = request.url.path.split("/")[3:]  # [id] or [id, "meanings"|"contexts", sub_id]
        item = self.items.get(int(parts[0]))
        if item is None:
            return _error(404, "VOCAB_NOT_FOUND", "指定された単語が見つかりません")
        body = json.loads(request.content) if request.content else {}
        if len(parts) == 1 and request.method == "DELETE":
            del self.items[item["id"]]
            return httpx.Response(204)
        if len(parts) == 1:
            if "headword" in body:
                taken = next(
                    (
                        i
                        for i in self.items.values()
                        if i["id"] != item["id"]
                        and headword_key(i["headword"]) == headword_key(body["headword"])
                    ),
                    None,
                )
                if taken:
                    return _error(409, "VOCAB_ALREADY_EXISTS", "同じ単語がすでに登録されています")
                item["headword"] = normalize_headword(body["headword"])
            for key in ("kind", "cefr"):
                if key in body:
                    item[key] = body[key]
            return httpx.Response(200, json=item)
        collection, sub_id = parts[1], int(parts[2])
        entries = item[collection]
        entry = next((e for e in entries if e["id"] == sub_id), None)
        if entry is None:
            return _error(404, "NOT_FOUND", "指定されたものが見つかりません")
        if request.method == "DELETE":
            if collection == "meanings" and len(entries) == 1:
                return _error(409, "LAST_MEANING", "最後の意味は消せません")
            entries.remove(entry)
            return httpx.Response(204)
        entry.update(body)
        return httpx.Response(200, json=item)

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
                    "id": len(item["contexts"]) + 1,
                    "english_sentence": sentence,
                    "japanese_translation": body.get("example_translation") or "",
                    "source": "mcp",
                }
            )
        return httpx.Response(201, json=item)


def _error(status: int, code: str, message: str) -> httpx.Response:
    return httpx.Response(status, json={"error": {"code": code, "message": message}})
