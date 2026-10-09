from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.schemas.entry import Formality, NonEmptyStr


class SuggestedExpression(BaseModel):
    english_text: NonEmptyStr
    formality: Formality
    nuance: str
    example_sentence: str
    example_translation: str


class AiUsage(BaseModel):
    input_tokens: int
    output_tokens: int


class AiSuggestion(BaseModel):
    expressions: list[SuggestedExpression] = Field(min_length=1)
    model: str
    usage: AiUsage


class SuggestRequest(BaseModel):
    japanese_text: Annotated[NonEmptyStr, StringConstraints(max_length=500)]


class DuplicateCandidate(BaseModel):
    entry_id: int
    japanese_text: str
    similarity: float


class SuggestResponse(AiSuggestion):
    duplicate_candidates: list[DuplicateCandidate]
