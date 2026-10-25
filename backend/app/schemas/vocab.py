from typing import Literal

from pydantic import BaseModel

from app.schemas.common import NonEmptyStr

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
