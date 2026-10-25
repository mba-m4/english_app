from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import NonEmptyStr
from app.schemas.entry import Formality, SimilarEntryRead

VocabKind = Literal["word", "idiom"]
Cefr = Literal["A1", "A2", "B1", "B2", "C1", "C2"]


class SuggestedVocab(BaseModel):
    """A word or idiom the AI found in a suggested expression."""

    surface: NonEmptyStr  # as written in the expression
    headword: NonEmptyStr
    kind: VocabKind
    part_of_speech: str
    meaning_ja: NonEmptyStr  # meaning in this expression
    cefr: Cefr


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
