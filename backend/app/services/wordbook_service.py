from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Entry, Tag
from app.schemas.entry import ExampleSentenceCreate, ExpressionCreate
from app.schemas.wordbook import ImportResult, Wordbook, WordbookEntry
from app.services.embedding_service import Embedder, embed_entries
from app.services.entry_service import build_expression
from app.services.text_similarity import same_text_key
from app.services.vocab_service import register_vocabulary


def export_wordbook(db: Session) -> Wordbook:
    entries = db.scalars(select(Entry).order_by(Entry.id))
    return Wordbook(
        version=1,
        exported_at=datetime.now(UTC),
        entries=[
            WordbookEntry(
                type=entry.type,  # type: ignore[arg-type]
                japanese_text=entry.japanese_text,
                note=entry.note,
                tags=[tag.name for tag in entry.tags],
                expressions=[
                    ExpressionCreate(
                        english_text=e.english_text,
                        formality=e.formality,  # type: ignore[arg-type]
                        nuance=e.nuance,
                        source=e.source,  # type: ignore[arg-type]
                        example_sentences=[
                            ExampleSentenceCreate(
                                english_sentence=s.english_sentence,
                                japanese_translation=s.japanese_translation,
                            )
                            for s in e.example_sentences
                        ],
                    )
                    for e in entry.expressions
                ],
            )
            for entry in entries
        ],
    )


def import_wordbook(db: Session, embedder: Embedder, wordbook: Wordbook) -> ImportResult:
    """Adds entries whose text is new (all in one commit); the rest are reported as skipped."""
    seen = {same_text_key(text) for text in db.scalars(select(Entry.japanese_text))}
    tags = {tag.name: tag for tag in db.scalars(select(Tag))}
    created: list[Entry] = []
    skipped: list[str] = []
    for item in wordbook.entries:
        key = same_text_key(item.japanese_text)
        if key in seen:
            skipped.append(item.japanese_text)
            continue
        seen.add(key)
        for name in item.tags:
            if name not in tags:
                tags[name] = Tag(name=name)
        entry = Entry(
            type=item.type,
            japanese_text=item.japanese_text,
            note=item.note,
            tags=[tags[name] for name in dict.fromkeys(item.tags)],
            expressions=[build_expression(e) for e in item.expressions],
        )
        db.add(entry)
        register_vocabulary(
            db,
            [(e, d.vocabulary) for e, d in zip(entry.expressions, item.expressions, strict=True)],
            entry.tags,
        )
        # Flush so later entries find the words this one registered.
        db.flush()
        created.append(entry)
    if created:
        embed_entries(db, embedder, created)
    db.commit()
    return ImportResult(created=len(created), skipped=skipped)
