from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

EntryType = Literal["word", "phrase"]
Formality = Literal["casual", "neutral", "formal", "slang"]
Source = Literal["ai", "manual"]
NonEmptyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class ExampleSentenceCreate(BaseModel):
    english_sentence: NonEmptyStr
    japanese_translation: NonEmptyStr


class ExpressionCreate(BaseModel):
    english_text: NonEmptyStr
    formality: Formality
    nuance: str | None = None
    source: Source
    example_sentences: list[ExampleSentenceCreate] = []


class EntryCreate(BaseModel):
    type: EntryType
    japanese_text: NonEmptyStr
    note: str | None = None
    expressions: list[ExpressionCreate] = []


class ExampleSentenceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    english_sentence: str
    japanese_translation: str


class ExpressionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    english_text: str
    formality: Formality
    nuance: str | None
    source: Source
    example_sentences: list[ExampleSentenceRead]


class EntryDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: EntryType
    japanese_text: str
    note: str | None
    expressions: list[ExpressionRead]
    created_at: datetime
    updated_at: datetime


class EntrySummary(BaseModel):
    id: int
    type: EntryType
    japanese_text: str
    expression_count: int


class EntryList(BaseModel):
    items: list[EntrySummary]
    total: int
    page: int
    page_size: int
