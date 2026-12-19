from datetime import date, datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import NonEmptyStr

Course = Literal["grammar", "ielts"]


class LessonRef(BaseModel):
    """Enough to link to a lesson: 第1章 3. 主語と動詞の一致."""

    id: int
    label: str
    title: str


class LessonSummary(BaseModel):
    id: int
    # Its number in the course: "3." (grammar numbers run through the chapters).
    label: str
    title: str
    cefr: str | None
    focus: bool
    # Claude has written its body.
    written: bool
    read: bool


class ChapterRead(BaseModel):
    id: int
    # The IELTS part, or "personal"; null for ordinary chapters.
    key: str | None
    # "第1章", or the title itself where chapters are not numbered.
    label: str
    title: str
    personal: bool
    lessons: list[LessonSummary]


class SyllabusRead(BaseModel):
    course: Course
    chapters: list[ChapterRead]


class LessonRead(BaseModel):
    id: int
    course: Course
    chapter_id: int
    # The IELTS part, or "personal"; null for ordinary chapters.
    chapter_key: str | None
    chapter_title: str
    # Where it sits: "第2章 7.", "あなた専用 1.", "Writing Task 2 1.".
    label: str
    title: str
    cefr: str | None
    goal: str
    focus: bool
    body: str | None
    notes: str
    read: bool
    updated_at: datetime
    exercise_count: int = 0
    prev_id: int | None
    next_id: int | None


class LessonIn(BaseModel):
    title: NonEmptyStr
    cefr: str | None = None
    goal: str = ""
    focus: bool = False
    # Put it right after this lesson of the chapter; at the end when omitted.
    after_lesson_id: int | None = None


class LessonUpdate(BaseModel):
    title: NonEmptyStr | None = None
    cefr: str | None = None
    goal: str | None = None
    focus: bool | None = None
    # The lesson itself (Markdown); writing it fills the slot.
    body: NonEmptyStr | None = None


class LessonMove(BaseModel):
    # Another chapter of the same course; the same chapter when omitted.
    chapter_id: int | None = None
    # 0 is the top of the chapter.
    position: Annotated[int, Field(ge=0)]


class LessonNote(BaseModel):
    question: NonEmptyStr
    answer: NonEmptyStr


class ReadMark(BaseModel):
    read: bool


ExerciseKind = Literal["choice", "fill", "correct", "reorder", "transform"]


class ExerciseIn(BaseModel):
    kind: ExerciseKind
    prompt: NonEmptyStr
    # choice: the options; reorder: the pieces in the right order (the app shuffles them).
    choices: list[NonEmptyStr] = []
    # Every answer to accept; the first is the one shown.
    answers: Annotated[list[NonEmptyStr], Field(min_length=1)]
    explanation: str = ""
    origin: str = ""

    @model_validator(mode="after")
    def _choices_where_needed(self) -> Self:
        if self.kind in ("choice", "reorder") and len(self.choices) < 2:
            raise ValueError("choice と reorder には choices が2つ以上必要です")
        return self


class ExerciseUpdate(BaseModel):
    prompt: NonEmptyStr | None = None
    choices: list[NonEmptyStr] | None = None
    answers: Annotated[list[NonEmptyStr], Field(min_length=1)] | None = None
    explanation: str | None = None


class ExerciseRead(BaseModel):
    """A question as the learner sees it: no answers until answered."""

    id: int
    lesson_id: int
    kind: ExerciseKind
    prompt: str
    choices: list[str]
    origin: str
    due_on: date | None


class ExerciseWithAnswers(ExerciseRead):
    """For whoever writes the exercises, to review them."""

    answers: list[str]
    explanation: str


class DueExercise(ExerciseRead):
    lesson: LessonRef


class AttemptIn(BaseModel):
    answer: str


class AttemptResult(BaseModel):
    correct: bool
    answers: list[str]
    explanation: str
    due_on: date


class WeakPoint(BaseModel):
    lesson: LessonRef
    attempts: int
    misses: int
    # Fixes in diaries and essays that point to this lesson.
    corrections: int
