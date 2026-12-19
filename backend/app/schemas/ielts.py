from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import NonEmptyStr
from app.schemas.diary import (
    DiaryCorrectionIn,
    DiaryCorrectionRead,
    DiaryWordIn,
    DiaryWordRead,
    IeltsScores,
    ModelNoteIn,
    ModelNoteRead,
)

IeltsPart = Literal[
    "writing_task1",
    "writing_task2",
    "reading_section1",
    "reading_section2",
    "reading_section3",
    "listening_part1",
    "listening_part2",
    "listening_part3",
    "listening_part4",
    "speaking_part1",
    "speaking_part2",
    "speaking_part3",
]
WritingPart = Literal["writing_task1", "writing_task2"]
EssayStatus = Literal["submitted", "graded"]


class LessonIn(BaseModel):
    part: IeltsPart
    title: NonEmptyStr
    # Markdown: headings, lists, bold, tables.
    body: NonEmptyStr


class LessonUpdate(BaseModel):
    part: IeltsPart | None = None
    title: NonEmptyStr | None = None
    body: NonEmptyStr | None = None


class LessonSummary(BaseModel):
    id: int
    part: IeltsPart
    title: str
    updated_at: datetime


class LessonRead(LessonSummary):
    body: str


class PromptIn(BaseModel):
    part: WritingPart
    essay_type: str = ""
    prompt: NonEmptyStr


class PromptRead(PromptIn):
    id: int
    created_at: datetime
    # Essays written on it so far.
    essay_count: int = 0


class EssayIn(BaseModel):
    prompt_id: int
    text: NonEmptyStr
    seconds_spent: int | None = Field(default=None, ge=0)


class EssayFeedbackIn(BaseModel):
    """Claude's grading, the same parts as a corrected diary."""

    corrected_text: NonEmptyStr
    model_text: NonEmptyStr
    model_translation: str = ""
    comment: str = ""
    scores: IeltsScores
    corrections: list[DiaryCorrectionIn] = []
    model_notes: list[ModelNoteIn] = []
    words: list[DiaryWordIn] = []


class EssayFeedbackRead(BaseModel):
    corrected_text: str
    model_text: str
    model_translation: str
    comment: str
    scores: IeltsScores
    overall_band: float
    corrections: list[DiaryCorrectionRead]
    model_notes: list[ModelNoteRead]


class EssaySummary(BaseModel):
    id: int
    part: WritingPart
    prompt: str
    word_count: int
    submitted_at: datetime
    # None until Claude grades it.
    overall_band: float | None


class EssayRead(BaseModel):
    id: int
    part: WritingPart
    prompt_id: int | None
    prompt: str
    text: str
    word_count: int
    seconds_spent: int | None
    submitted_at: datetime
    graded_at: datetime | None
    feedback: EssayFeedbackRead | None
    words: list[DiaryWordRead]
