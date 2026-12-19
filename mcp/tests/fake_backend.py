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
        self.chapters: dict[int, dict[str, Any]] = {}
        self.exercises: dict[int, dict[str, Any]] = {}
        self.weak: list[dict[str, Any]] = []
        self.topics: list[dict[str, Any]] = []
        self.topic_posts: list[tuple[int, list[str]]] = []
        self.today: dict[str, Any] = {"minutes": 30, "total_minutes": 0, "items": []}
        self.reviews: list[dict[str, Any]] = []
        self.prompts: dict[int, dict[str, Any]] = {}
        self.essays: dict[int, dict[str, Any]] = {}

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
        if path == "/api/reviews":
            if request.method == "GET":
                return httpx.Response(200, json=list(reversed(self.reviews)))
            body = json.loads(request.content)
            review = {
                "id": len(self.reviews) + 1,
                "week_end": "2026-10-11",
                "reviewed_on": "2026-10-11",
                **body,
            }
            self.reviews.append(review)
            return httpx.Response(201, json=review)
        if path == "/api/today":
            return httpx.Response(200, json=self.today)
        if path == "/api/ielts/topics":
            return httpx.Response(200, json=self.topics)
        if path.startswith("/api/ielts/topics/"):
            topic_id = int(path.split("/")[4])
            words = json.loads(request.content)
            self.topic_posts.append((topic_id, [w["headword"] for w in words]))
            added = [
                {"id": 100 + i, "kind": w.get("kind", "word"), "headword": w["headword"]}
                for i, w in enumerate(words)
            ]
            return httpx.Response(201, json=added)
        if path.startswith("/api/ielts/"):
            return self._ielts(request)
        if path.startswith("/api/curriculum/"):
            return self._curriculum(request)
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

    def add_chapter(
        self,
        course: str,
        title: str,
        lessons: list[tuple[str, str, bool]],
        *,
        key: str | None = None,
    ) -> int:
        chapter_id = len(self.chapters) + 1
        self.chapters[chapter_id] = {
            "id": chapter_id,
            "course": course,
            "key": key,
            "title": title,
            "lesson_ids": [],
        }
        for title_, cefr, focus in lessons:
            self._new_lesson(chapter_id, {"title": title_, "cefr": cefr, "focus": focus})
        return chapter_id

    def _new_lesson(self, chapter_id: int, data: dict[str, Any], at: int | None = None) -> int:
        lesson_id = max(self.lessons, default=0) + 1
        self.lessons[lesson_id] = {
            "id": lesson_id,
            "chapter_id": chapter_id,
            "title": data["title"],
            "cefr": data.get("cefr"),
            "goal": data.get("goal", ""),
            "focus": data.get("focus", False),
            "body": None,
            "notes": "",
            "read": False,
        }
        ids = self.chapters[chapter_id]["lesson_ids"]
        ids.insert(len(ids) if at is None else at, lesson_id)
        return lesson_id

    def _places(self, course: str) -> tuple[dict[int, str], dict[int, str], list[int]]:
        labels: dict[int, str] = {}
        numbers: dict[int, str] = {}
        order: list[int] = []
        running = numbered = 0
        for chapter in self.chapters.values():
            if chapter["course"] != course:
                continue
            if chapter["key"] is not None:
                labels[chapter["id"]] = chapter["title"]
                for i, lesson_id in enumerate(chapter["lesson_ids"], start=1):
                    numbers[lesson_id] = f"{i}."
            else:
                numbered += 1
                labels[chapter["id"]] = f"第{numbered}章"
                for lesson_id in chapter["lesson_ids"]:
                    running += 1
                    numbers[lesson_id] = f"{running}."
            order += chapter["lesson_ids"]
        return labels, numbers, order

    def _lesson_read(self, lesson_id: int) -> dict[str, Any]:
        lesson = self.lessons[lesson_id]
        chapter = self.chapters[lesson["chapter_id"]]
        labels, numbers, order = self._places(chapter["course"])
        i = order.index(lesson_id)
        return {
            **lesson,
            "course": chapter["course"],
            "chapter_title": chapter["title"],
            "label": f"{labels[chapter['id']]} {numbers[lesson_id]}",
            "prev_id": order[i - 1] if i > 0 else None,
            "next_id": order[i + 1] if i + 1 < len(order) else None,
        }

    def _curriculum(self, request: httpx.Request) -> httpx.Response:
        parts = request.url.path.split("/")[3:]
        method = request.method
        if parts[0] == "courses":
            course = parts[1]
            labels, numbers, _ = self._places(course)
            chapters = [
                {
                    "id": c["id"],
                    "key": c["key"],
                    "label": labels[c["id"]],
                    "title": c["title"],
                    "personal": c["key"] == "personal",
                    "lessons": [
                        {
                            "id": i,
                            "label": numbers[i],
                            "title": self.lessons[i]["title"],
                            "cefr": self.lessons[i]["cefr"],
                            "focus": self.lessons[i]["focus"],
                            "written": self.lessons[i]["body"] is not None,
                            "read": self.lessons[i]["read"],
                        }
                        for i in c["lesson_ids"]
                    ],
                }
                for c in self.chapters.values()
                if c["course"] == course
            ]
            return httpx.Response(200, json={"course": course, "chapters": chapters})
        if parts[0] == "weak-points":
            return httpx.Response(200, json=self.weak)
        if parts[0] == "exercises":
            exercise = self.exercises[int(parts[1])]
            if method == "DELETE":
                del self.exercises[exercise["id"]]
                return httpx.Response(204)
            exercise.update(json.loads(request.content))
            return httpx.Response(200, json=exercise)
        if len(parts) == 3 and parts[2] == "exercises":
            lesson_id = int(parts[1])
            if method == "GET":
                mine = [e for e in self.exercises.values() if e["lesson_id"] == lesson_id]
                return httpx.Response(200, json=mine)
            added = []
            for body in json.loads(request.content):
                exercise_id = max(self.exercises, default=0) + 1
                self.exercises[exercise_id] = {
                    "id": exercise_id,
                    "lesson_id": lesson_id,
                    "choices": [],
                    "origin": "",
                    "explanation": "",
                    **body,
                }
                added.append(self.exercises[exercise_id])
            return httpx.Response(201, json=added)
        if parts[0] == "chapters":
            chapter = self.chapters[int(parts[1])]
            body = json.loads(request.content)
            at = None
            if body.get("after_lesson_id"):
                at = chapter["lesson_ids"].index(body["after_lesson_id"]) + 1
            return httpx.Response(
                201, json=self._lesson_read(self._new_lesson(chapter["id"], body, at))
            )
        if len(parts) == 1:
            params = request.url.params
            _, _, order = self._places(params["course"])
            written = params.get("written")
            chosen = [
                i
                for i in order
                if written is None or (self.lessons[i]["body"] is not None) == (written == "true")
            ]
            limit = int(params.get("limit", 20))
            return httpx.Response(200, json=[self._lesson_read(i) for i in chosen[:limit]])
        lesson_id = int(parts[1])
        if lesson_id not in self.lessons:
            return _error(404, "CURRICULUM_NOT_FOUND", "指定された講義が見つかりません")
        lesson = self.lessons[lesson_id]
        action = parts[2] if len(parts) > 2 else None
        if method == "DELETE":
            self.chapters[lesson["chapter_id"]]["lesson_ids"].remove(lesson_id)
            del self.lessons[lesson_id]
            return httpx.Response(204)
        if method == "PATCH":
            lesson.update(json.loads(request.content))
        elif action == "move":
            body = json.loads(request.content)
            self.chapters[lesson["chapter_id"]]["lesson_ids"].remove(lesson_id)
            lesson["chapter_id"] = body.get("chapter_id") or lesson["chapter_id"]
            self.chapters[lesson["chapter_id"]]["lesson_ids"].insert(body["position"], lesson_id)
        elif action == "notes":
            body = json.loads(request.content)
            lesson["notes"] += f"\n\n### Q. {body['question']}\n\n{body['answer']}"
        return httpx.Response(200, json=self._lesson_read(lesson_id))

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
