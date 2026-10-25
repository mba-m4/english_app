from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import NonEmptyStr
from app.schemas.entry import EntryType, ExpressionCreate
from app.schemas.vocab import Cefr, VocabKind


class WordbookEntry(BaseModel):
    type: EntryType
    japanese_text: NonEmptyStr
    note: str | None = None
    tags: list[NonEmptyStr] = []
    expressions: list[ExpressionCreate] = Field(min_length=1)


class WordbookMeaning(BaseModel):
    meaning_ja: NonEmptyStr
    part_of_speech: str | None = None


class WordbookWord(BaseModel):
    """A word with every meaning, its level and scenes, including the user's edits.

    Kept apart from the phrases so words whose phrases were deleted are not lost.
    """

    kind: VocabKind
    headword: NonEmptyStr
    cefr: Cefr | None = None
    meanings: list[WordbookMeaning] = []
    tags: list[NonEmptyStr] = []


class Wordbook(BaseModel):
    """Shareable word book: entries with their expressions, examples and tag names,
    and the words split from them.

    Ids and study progress are left out so it can be imported anywhere.
    """

    version: Literal[1]
    exported_at: datetime | None = None
    entries: list[WordbookEntry]
    words: list[WordbookWord] = []


class ImportResult(BaseModel):
    created: int
    skipped: list[str]
