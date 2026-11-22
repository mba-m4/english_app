from datetime import UTC, datetime

from sqlalchemy import func, select, tuple_
from sqlalchemy.orm import Session

from app.models import Entry, Tag, VocabItem, VocabOccurrence
from app.schemas.entry import ExampleSentenceCreate, ExpressionCreate
from app.schemas.vocab import SuggestedVocab
from app.schemas.wordbook import (
    ImportResult,
    Wordbook,
    WordbookEntry,
    WordbookMeaning,
    WordbookWord,
)
from app.services.embedding_service import Embedder, embed_entries
from app.services.entry_service import build_expression
from app.services.text_similarity import same_text_key
from app.services.vocab_service import (
    add_meaning,
    display_headword,
    headword_key,
    register_vocabulary,
)


def _vocabulary(db: Session) -> dict[int, list[SuggestedVocab]]:
    """Per expression id, the words in it with the meaning they have there."""
    occurrences = db.scalars(
        select(VocabOccurrence)
        .join(VocabItem)
        .where(VocabOccurrence.meaning_id.is_not(None))
        .order_by(VocabItem.kind, VocabItem.headword)
    )
    vocabulary: dict[int, list[SuggestedVocab]] = {}
    for o in occurrences:
        assert o.meaning is not None
        vocabulary.setdefault(o.expression_id, []).append(
            SuggestedVocab(
                surface=o.item.headword,
                headword=o.item.headword,
                kind=o.item.kind,  # type: ignore[arg-type]
                part_of_speech=o.meaning.part_of_speech or "",
                meaning_ja=o.meaning.meaning_ja,
                cefr=o.item.cefr,  # type: ignore[arg-type]
            )
        )
    return vocabulary


def _words(db: Session) -> list[WordbookWord]:
    return [
        WordbookWord(
            kind=item.kind,  # type: ignore[arg-type]
            headword=item.headword,
            cefr=item.cefr,  # type: ignore[arg-type]
            meanings=[
                WordbookMeaning(meaning_ja=m.meaning_ja, part_of_speech=m.part_of_speech)
                for m in item.meanings
            ],
            tags=[tag.name for tag in item.tags],
        )
        for item in db.scalars(select(VocabItem).order_by(VocabItem.kind, VocabItem.headword))
    ]


def export_wordbook(db: Session) -> Wordbook:
    entries = db.scalars(select(Entry).order_by(Entry.id))
    vocabulary = _vocabulary(db)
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
                        vocabulary=vocabulary.get(e.id, []),
                    )
                    for e in entry.expressions
                ],
            )
            for entry in entries
        ],
        words=_words(db),
    )


def _import_words(
    db: Session, wordbook: Wordbook, tags: dict[str, Tag], new_keys: set[tuple[str, str]]
) -> None:
    """Adds the file's meanings, levels and scenes to the words.

    Words this import created take the file's level and scenes as they are; words
    already in the book keep their level (unless undetermined) and gain the scenes.
    """
    keys = {(w.kind, headword_key(w.headword)) for w in wordbook.words}
    items = {
        (i.kind, headword_key(i.headword)): i
        for i in db.scalars(
            select(VocabItem).where(
                tuple_(VocabItem.kind, func.lower(VocabItem.headword)).in_(keys)
            )
        )
    }
    for word in wordbook.words:
        key = (word.kind, headword_key(word.headword))
        item = items.get(key)
        if item is None:
            item = items[key] = VocabItem(kind=key[0], headword=display_headword(word.headword))
            db.add(item)
            new_keys.add(key)
        for meaning in word.meanings:
            add_meaning(item, meaning.meaning_ja, meaning.part_of_speech)
        for name in word.tags:
            if name not in tags:
                tags[name] = Tag(name=name)
        if key in new_keys:
            item.cefr = word.cefr
            item.tags = [tags[name] for name in dict.fromkeys(word.tags)]
        else:
            item.cefr = item.cefr or word.cefr
            item.tags.extend(tags[n] for n in dict.fromkeys(word.tags) if tags[n] not in item.tags)


def import_wordbook(db: Session, embedder: Embedder, wordbook: Wordbook) -> ImportResult:
    """Adds entries whose text is new (all in one commit); the rest are reported as skipped."""
    seen = {same_text_key(text) for text in db.scalars(select(Entry.japanese_text))}
    tags = {tag.name: tag for tag in db.scalars(select(Tag))}
    created: list[Entry] = []
    skipped: list[str] = []
    word_keys: set[tuple[str, str]] = {(w.kind, headword_key(w.headword)) for w in wordbook.words}
    known: set[tuple[str, str]] = set()
    if word_keys:
        rows = db.execute(
            select(VocabItem.kind, VocabItem.headword).where(
                tuple_(VocabItem.kind, func.lower(VocabItem.headword)).in_(word_keys)
            )
        )
        known = {(kind, headword_key(headword)) for kind, headword in rows}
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
    if wordbook.words:
        _import_words(db, wordbook, tags, word_keys - known)
    if created:
        embed_entries(db, embedder, created)
    db.commit()
    return ImportResult(created=len(created), skipped=skipped)
