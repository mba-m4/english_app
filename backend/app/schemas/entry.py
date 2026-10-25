from datetime import UTC, datetime
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    StringConstraints,
    model_validator,
)

from app.schemas.common import NonEmptyStr
from app.schemas.tag import TagRead
from app.schemas.vocab import SuggestedVocab

EntryType = Literal["word", "phrase"]
Formality = Literal["casual", "neutral", "formal", "slang"]
Source = Literal["ai", "manual"]


def _to_utc_iso(value: datetime) -> str:
    # SQLite's CURRENT_TIMESTAMP is UTC but comes back naive; mark it so browsers don't
    # misread it as local time.
    if value.tzinfo is not None:
        value = value.astimezone(UTC).replace(tzinfo=None)
    return value.isoformat() + "Z"


UtcDateTime = Annotated[datetime, PlainSerializer(_to_utc_iso, return_type=str)]


class ExampleSentenceCreate(BaseModel):
    english_sentence: NonEmptyStr
    japanese_translation: NonEmptyStr


class ExpressionCreate(BaseModel):
    english_text: NonEmptyStr
    formality: Formality
    nuance: str | None = None
    source: Source
    example_sentences: list[ExampleSentenceCreate] = []
    # From the AI suggestion; words without AI info are still registered, undetermined.
    # Input only, so it stays out of the word book export.
    vocabulary: list[SuggestedVocab] = Field(default=[], exclude=True)


class EntryCreate(BaseModel):
    type: EntryType
    japanese_text: NonEmptyStr
    note: str | None = None
    tag_ids: list[int] = []
    expressions: list[ExpressionCreate] = Field(min_length=1)


class ExpressionUpdate(BaseModel):
    """Partial update: omitted fields are untouched; only `nuance` may be set to null."""

    english_text: NonEmptyStr | None = None
    formality: Formality | None = None
    nuance: str | None = None

    @model_validator(mode="after")
    def _reject_null_required_fields(self) -> Self:
        for field in ("english_text", "formality"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class ExampleSentenceUpdate(BaseModel):
    """Partial update: omitted fields are untouched; null is not allowed."""

    english_sentence: NonEmptyStr | None = None
    japanese_translation: NonEmptyStr | None = None

    @model_validator(mode="after")
    def _reject_nulls(self) -> Self:
        for field in self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class ExpressionsAdd(BaseModel):
    expressions: list[ExpressionCreate] = Field(min_length=1)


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


class SimilarEntryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    entry_id: int
    japanese_text: str
    similarity: float


class JapaneseTextRequest(BaseModel):
    japanese_text: Annotated[NonEmptyStr, StringConstraints(max_length=500)]


class DuplicatesResponse(BaseModel):
    duplicate_candidates: list[SimilarEntryRead]


class EntryDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: EntryType
    japanese_text: str
    note: str | None
    tags: list[TagRead]
    expressions: list[ExpressionRead]
    similar_entries: list[SimilarEntryRead] = []
    created_at: UtcDateTime
    updated_at: UtcDateTime


class EntrySummary(BaseModel):
    id: int
    type: EntryType
    japanese_text: str
    expression_count: int
    # The earliest remaining expression, so the list shows a meaning without opening the entry.
    first_expression: str | None
    tags: list[TagRead]
    created_at: UtcDateTime


EntrySort = Literal["newest", "oldest"]
AddedWithin = Literal["today", "week"]


class EntryList(BaseModel):
    items: list[EntrySummary]
    total: int
    page: int
    page_size: int


class EntryUpdate(BaseModel):
    """Partial update: omitted fields are untouched; only `note` may be set to null.

    `tag_ids`, when given, replaces the entry's whole tag set.
    """

    type: EntryType | None = None
    japanese_text: NonEmptyStr | None = None
    note: str | None = None
    tag_ids: list[int] | None = None

    @model_validator(mode="after")
    def _reject_null_required_fields(self) -> Self:
        for field in ("type", "japanese_text", "tag_ids"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self
