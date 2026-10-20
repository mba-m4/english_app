from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.schemas.entry import EntryType, ExpressionRead
from app.services.srs import BoardColumn, MasteryStatus

# ja_to_en_input: the learner types the English instead of picking a choice.
QuizType = Literal["ja_to_en", "en_to_ja", "ja_to_en_input"]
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


class SessionResponse(BaseModel):
    items: list[QuizItem]


class ReviewRequest(BaseModel):
    quiz_type: QuizType
    selected_answer: str | None = None
    response_time_ms: Annotated[int, Field(ge=0)] | None = None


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
