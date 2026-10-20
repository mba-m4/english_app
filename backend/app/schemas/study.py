from datetime import date
from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, model_validator

from app.schemas.entry import EntryType, ExpressionRead
from app.services.srs import BoardColumn, MasteryStatus, SelfGrade

# ja_to_en_input: the learner types the English instead of picking a choice.
# flashcard: the learner flips the card and grades their own recall.
# cloze: pick the expression that fills the blank in its example sentence.
# speaking: say the English; the browser's transcript is graded like typed input.
QuizType = Literal["ja_to_en", "en_to_ja", "ja_to_en_input", "flashcard", "cloze", "speaking"]
ReviewResult = Literal["correct", "incorrect", "skip"]


class StudyOverview(BaseModel):
    total: int
    due_count: int
    status_counts: dict[MasteryStatus, int]
    reviews_today: int
    daily_goal: int
    time_limit_seconds: int | None


class SessionRequest(BaseModel):
    status: MasteryStatus | Literal["all"] = "all"
    limit: Annotated[int, Field(ge=1, le=100)] = 20
    quiz_type: QuizType = "ja_to_en"
    tag_id: int | None = None


class QuizItem(BaseModel):
    study_item_id: int
    expression_id: int
    entry_id: int
    quiz_type: QuizType
    status: MasteryStatus
    prompt: str
    choices: list[str]
    # Only flashcards carry the answer, for the back of the card.
    answer: str | None = None
    # Cloze items carry the example's Japanese translation.
    hint: str | None = None


class SessionResponse(BaseModel):
    items: list[QuizItem]


class ReviewRequest(BaseModel):
    quiz_type: QuizType
    selected_answer: str | None = None
    self_grade: SelfGrade | None = None
    response_time_ms: Annotated[int, Field(ge=0)] | None = None

    @model_validator(mode="after")
    def _only_flashcards_are_self_graded(self) -> Self:
        # Every other quiz type is graded by the server from selected_answer.
        if (self.quiz_type == "flashcard") != (self.self_grade is not None):
            raise ValueError("self_grade is required for flashcards and only for them")
        return self


class ReviewResponse(BaseModel):
    study_item_id: int
    result: ReviewResult
    correct_answer: str
    interval_days: int
    due_date: date
    status: MasteryStatus
    # The studied expression with its nuance and examples, for the answer explanation.
    entry_id: int
    japanese_text: str
    expression: ExpressionRead


class WeakExpression(BaseModel):
    study_item_id: int
    entry_id: int
    english_text: str
    japanese_text: str
    miss_count: int


class StudyStats(BaseModel):
    total_reviews: int
    reviews_today: int
    accuracy: float | None
    streak_days: int
    mastered_ratio: float
    weak_expressions: list[WeakExpression]


class BoardCard(BaseModel):
    entry_id: int
    type: EntryType
    japanese_text: str
    # The entry's best-remembered expression decides its column.
    english_text: str
    expression_count: int
    retention: float | None
    due_date: date | None


class BoardResponse(BaseModel):
    columns: dict[BoardColumn, list[BoardCard]]


class CalendarDay(BaseModel):
    date: date
    reviews: int


class ForecastDay(BaseModel):
    date: date
    due: int


class StudyCalendar(BaseModel):
    days: list[CalendarDay]
    forecast: list[ForecastDay]
