"""Register the words and idioms of saved phrases in the word book."""

from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session

from app.models import Expression, Tag, VocabItem, VocabMeaning, VocabOccurrence
from app.schemas.vocab import SuggestedVocab
from app.services.vocab_extract import extract_lemmas

Key = tuple[str, str]  # (kind, headword)


def normalize_headword(headword: str) -> str:
    text = " ".join(headword.replace("’", "'").split())
    return "I" if text.lower() == "i" else text.lower()


def _wanted(
    expression: Expression, vocabulary: list[SuggestedVocab]
) -> list[tuple[Key, SuggestedVocab | None]]:
    """Every (kind, headword) in the expression, with the AI's info when it gave any."""
    info: dict[Key, SuggestedVocab] = {}
    for v in vocabulary:
        info.setdefault((v.kind, normalize_headword(v.headword)), v)
    headwords = {v.surface: normalize_headword(v.headword) for v in vocabulary if v.kind == "word"}
    keys = [("word", lemma) for lemma in extract_lemmas(expression.english_text, headwords)]
    # The AI may list words the splitter missed, and idioms it can't find at all.
    keys += [key for key in info if key not in keys]
    return [(key, info.get(key)) for key in keys]


def register_vocabulary(
    db: Session,
    expressions: list[tuple[Expression, list[SuggestedVocab]]],
    tags: list[Tag],
) -> None:
    """Get-or-create a VocabItem for each word/idiom and link it to the expression.

    Known items are not duplicated: a new meaning is appended only if it differs, and
    an undetermined CEFR level is filled in; a level already set is kept.
    """
    wanted = [
        (expression, _wanted(expression, vocabulary)) for expression, vocabulary in expressions
    ]
    all_keys = {key for _, pairs in wanted for key, _ in pairs}
    if not all_keys:
        return
    items: dict[Key, VocabItem] = {
        (item.kind, item.headword): item
        for item in db.scalars(
            select(VocabItem).where(tuple_(VocabItem.kind, VocabItem.headword).in_(all_keys))
        )
    }

    for expression, pairs in wanted:
        for key, info in pairs:
            item = items.get(key)
            if item is None:
                item = VocabItem(kind=key[0], headword=key[1])
                db.add(item)
                items[key] = item
            meaning = _meaning(item, info)
            if info is not None and item.cefr is None:
                item.cefr = info.cefr
            if not any(o.expression is expression for o in item.occurrences):
                item.occurrences.append(VocabOccurrence(expression=expression, meaning=meaning))
            item.tags.extend(tag for tag in tags if tag not in item.tags)


def _meaning(item: VocabItem, info: SuggestedVocab | None) -> VocabMeaning | None:
    if info is None:
        return None
    text = info.meaning_ja.strip()
    for meaning in item.meanings:
        if meaning.meaning_ja == text:
            return meaning
    meaning = VocabMeaning(meaning_ja=text, part_of_speech=info.part_of_speech or None)
    item.meanings.append(meaning)
    return meaning
