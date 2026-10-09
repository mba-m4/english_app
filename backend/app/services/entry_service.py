from sqlalchemy.orm import Session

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
