from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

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


class EntryUpdate(BaseModel):
    """Partial update: omitted fields are untouched; only `note` may be set to null."""

    type: EntryType | None = None
    japanese_text: NonEmptyStr | None = None
    note: str | None = None

    @model_validator(mode="after")
    def _reject_null_required_fields(self) -> Self:
        for field in ("type", "japanese_text"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self
