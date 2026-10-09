from fastapi import status
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Entry, ExampleSentence, Expression
from app.schemas.entry import EntryCreate


def create_entry(db: Session, data: EntryCreate) -> Entry:
    entry = Entry(
        type=data.type,
        japanese_text=data.japanese_text,
        note=data.note,
        expressions=[
            Expression(
                english_text=e.english_text,
                formality=e.formality,
                nuance=e.nuance,
                source=e.source,
                example_sentences=[
                    ExampleSentence(
                        english_sentence=s.english_sentence,
                        japanese_translation=s.japanese_translation,
                    )
                    for s in e.example_sentences
                ],
            )
            for e in data.expressions
        ],
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


class EntryNotFoundError(AppError):
    def __init__(self, entry_id: int) -> None:
        super().__init__(
            status.HTTP_404_NOT_FOUND,
            "ENTRY_NOT_FOUND",
            "指定されたentryが見つかりません",
            {"entry_id": entry_id},
        )


def get_entry(db: Session, entry_id: int) -> Entry:
    entry = db.get(Entry, entry_id)
    if entry is None:
        raise EntryNotFoundError(entry_id)
    return entry
