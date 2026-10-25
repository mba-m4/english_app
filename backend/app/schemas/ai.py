from pydantic import BaseModel, Field

from app.schemas.common import NonEmptyStr
from app.schemas.entry import Formality, SimilarEntryRead
from app.schemas.vocab import SuggestedVocab


class SuggestedExpression(BaseModel):
    english_text: NonEmptyStr
    formality: Formality
    nuance: str
    example_sentence: str
    example_translation: str
    vocabulary: list[SuggestedVocab] = []


class AiUsage(BaseModel):
    input_tokens: int
    output_tokens: int


class AiSuggestion(BaseModel):
    expressions: list[SuggestedExpression] = Field(min_length=1)
    model: str
    usage: AiUsage
    # Names of existing tags the AI picked as scenes.
    scene_tags: list[str] = []


class SuggestResponse(AiSuggestion):
    duplicate_candidates: list[SimilarEntryRead]
    suggested_tag_ids: list[int]
