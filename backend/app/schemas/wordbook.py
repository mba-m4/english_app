from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import NonEmptyStr
from app.schemas.entry import EntryType, ExpressionCreate


class WordbookEntry(BaseModel):
    type: EntryType
    japanese_text: NonEmptyStr
    note: str | None = None
    tags: list[NonEmptyStr] = []
    expressions: list[ExpressionCreate] = Field(min_length=1)


class Wordbook(BaseModel):
    """Shareable word book: entries with their expressions, examples and tag names.

    Ids and study progress are left out so it can be imported anywhere.
    """

    version: Literal[1]
    exported_at: datetime | None = None
    entries: list[WordbookEntry]


class ImportResult(BaseModel):
    created: int
    skipped: list[str]
