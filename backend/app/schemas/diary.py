from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.schemas.common import NonEmptyStr
from app.schemas.curriculum import LessonRef
from app.schemas.vocab import Cefr, VocabKind

CorrectionCategory = Literal["grammar", "vocabulary", "naturalness", "spelling", "punctuation"]
DiaryWordRole = Literal["used", "suggested"]
Band = Annotated[int, Field(ge=0, le=9)]


class CriterionScore(BaseModel):
    band: Band
    comment: str = ""


class IeltsScores(BaseModel):
    """The four IELTS Writing criteria, each banded 0-9."""

    task_response: CriterionScore
    coherence_cohesion: CriterionScore
    lexical_resource: CriterionScore
    grammatical_range_accuracy: CriterionScore


class DiaryCorrectionIn(BaseModel):
    original: NonEmptyStr
    corrected: str
    category: CorrectionCategory
    explanation: str
    # The grammar lesson the fix belongs to (an unknown id is dropped).
    lesson_id: int | None = None


class DiaryCorrectionRead(DiaryCorrectionIn):
    id: int
    lesson: LessonRef | None = None


class ModelNoteIn(BaseModel):
    """Why the AI's version is better than the corrected one at one point."""

    # The corrected diary's phrase; empty when the AI's version adds something new.
    corrected: str = ""
    model: NonEmptyStr
    explanation: NonEmptyStr


class ModelNoteRead(ModelNoteIn):
    id: int


class DiaryWordIn(BaseModel):
    """A word to keep: registered in the word book with its diary sentence as an example."""

    role: DiaryWordRole
    kind: VocabKind = "word"
    headword: NonEmptyStr
    meaning_ja: NonEmptyStr
    part_of_speech: str | None = None
    cefr: Cefr | None = None
    example_sentence: str | None = None
    example_translation: str | None = None


class DiaryWordRead(BaseModel):
    vocab_id: int
    role: DiaryWordRole
    kind: VocabKind
    headword: str
    meaning_ja: str
    cefr: str | None
    ipa: str | None


class DiaryIn(BaseModel):
    written_on: date | None = None
    original_text: NonEmptyStr
    corrected_text: NonEmptyStr
    model_text: NonEmptyStr
    model_translation: str = ""
    comment: str = ""
    scores: IeltsScores
    corrections: list[DiaryCorrectionIn] = []
    model_notes: list[ModelNoteIn] = []
    words: list[DiaryWordIn] = []


class DiaryUpdate(BaseModel):
    """Fields to replace; lists replace the whole list (words are added to the word book)."""

    written_on: date | None = None
    original_text: NonEmptyStr | None = None
    corrected_text: NonEmptyStr | None = None
    model_text: NonEmptyStr | None = None
    model_translation: str | None = None
    comment: str | None = None
    scores: IeltsScores | None = None
    corrections: list[DiaryCorrectionIn] | None = None
    model_notes: list[ModelNoteIn] | None = None
    words: list[DiaryWordIn] | None = None


class DiaryRead(BaseModel):
    id: int
    written_on: date
    original_text: str
    corrected_text: str
    model_text: str
    model_translation: str
    comment: str
    scores: IeltsScores
    # The mean of the four bands to the nearest half band, as IELTS reports it.
    overall_band: float
    corrections: list[DiaryCorrectionRead]
    model_notes: list[ModelNoteRead]
    words: list[DiaryWordRead]


class DiarySummary(BaseModel):
    id: int
    written_on: date
    excerpt: str
    overall_band: float
    word_count: int
    correction_count: int
