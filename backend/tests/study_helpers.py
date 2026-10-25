"""Seed the word book through the real save path for study tests."""

from datetime import date
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import StudyItem

TODAY = date(2026, 10, 10)


def vocab(
    headword: str,
    meaning: str,
    cefr: str = "A1",
    kind: str = "word",
    surface: str | None = None,
) -> dict[str, str]:
    return {
        "surface": surface or headword,
        "headword": headword,
        "kind": kind,
        "part_of_speech": "phrase" if kind == "idiom" else "adjective",
        "meaning_ja": meaning,
        "cefr": cefr,
    }


def save(
    client: TestClient,
    japanese: str,
    english: str,
    *vocabulary: dict[str, str],
    tag_ids: list[int] | None = None,
) -> dict[str, Any]:
    """Save a translated phrase. Only words given in `vocabulary` get a meaning, so
    only they can be studied; the rest of the phrase's words stay undetermined."""
    response = client.post(
        "/api/entries",
        json={
            "type": "phrase",
            "japanese_text": japanese,
            "tag_ids": tag_ids or [],
            "expressions": [
                {
                    "english_text": english,
                    "formality": "neutral",
                    "source": "ai",
                    "vocabulary": list(vocabulary),
                }
            ],
        },
    )
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def study_items(client: TestClient, db: Session) -> dict[str, StudyItem]:
    """Study items by headword (the overview creates the missing ones)."""
    client.get("/api/study/overview")
    db.expire_all()
    return {i.vocab_item.headword: i for i in db.scalars(select(StudyItem))}


def seed_feelings(client: TestClient) -> None:
    save(client, "眠い", "I'm sleepy.", vocab("sleepy", "眠い", "A2"))
    save(client, "おなかすいた", "I'm hungry.", vocab("hungry", "おなかがすいた"))
    save(client, "疲れた", "I'm exhausted.", vocab("exhausted", "疲れ切った", "B1"))
    save(client, "くたくた", "I'm beat.", vocab("beat", "くたくたの", "B2"))
