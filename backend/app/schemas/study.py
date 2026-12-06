from datetime import date, datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, model_validator

from app.core.clock import AddedWithin
from app.schemas.ai import AnswerExplanation
from app.schemas.vocab import Cefr, CefrFilter, VocabDetail, VocabKind
from app.services.srs import RecallState, SelfGrade

# ja_to_en_input: the learner types the English instead of picking a choice.
# flashcard: the learner flips the card and grades their own recall.
# cloze: pick the word that fills the blank in a phrase it was looked up in.
# speaking: say the English; the browser's transcript is graded like typed input.
QuizType = Literal["ja_to_en", "en_to_ja", "ja_to_en_input", "flashcard", "cloze", "speaking"]
ReviewResult = Literal["correct", "incorrect", "skip"]


class StudyOverview(BaseModel):
    total: int
    due_count: int
    status_counts: dict[RecallState, int]
    reviews_today: int
    daily_goal: int
    time_limit_seconds: int | None
    session_size: int


class SessionRequest(BaseModel):
    status: RecallState | Literal["all"] = "all"
    limit: Annotated[int, Field(ge=1, le=100)] = 20
    quiz_type: QuizType = "ja_to_en"
    # The same slices as the home tiles.
    kind: VocabKind | None = None
    cefr: CefrFilter | None = None
    tag_id: int | None = None
    added: AddedWithin | None = None


class QuizItem(BaseModel):
    study_item_id: int
    vocab_id: int
    quiz_type: QuizType
    status: RecallState
    prompt: str
    choices: list[str]
    # Only flashcards carry the answer, for the back of the card.
    answer: str | None = None
    # Cloze items carry the Japanese of the phrase.
    hint: str | None = None
    # Questions asked in Japanese show a sentence with the answer blanked out, and its
    # Japanese, when the word has one.
    example: str | None = None
    example_translation: str | None = None
    # The word's pronunciation (IPA, without slashes), when known.
    ipa: str | None = None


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
    status: RecallState
    # The studied word with its meanings and the phrases it came from, for the explanation.
    vocab: VocabDetail


class WeakWord(BaseModel):
    study_item_id: int
    vocab_id: int
    headword: str
    meaning_ja: str | None
    miss_count: int


class StudyStats(BaseModel):
    total_reviews: int
    reviews_today: int
    accuracy: float | None
    streak_days: int
    mastered_ratio: float
    weak_words: list[WeakWord]


class BoardCard(BaseModel):
    vocab_id: int
    kind: VocabKind
    headword: str
    cefr: Cefr | None
    meanings: list[str]
    retention: float | None
    due_date: date | None
    # For sorting the board: the last day it was answered (local), how often it was
    # missed (wrong or skipped), and when it joined the word book.
    last_studied: date | None = None
    misses: int = 0
    added_at: datetime


class BoardMove(BaseModel):
    """Drop a card into a board column: the word is rescheduled to match it."""

    state: RecallState


class BoardResponse(BaseModel):
    columns: dict[RecallState, list[BoardCard]]


class CalendarDay(BaseModel):
    date: date
    reviews: int


class ForecastDay(BaseModel):
    date: date
    due: int


class StudyCalendar(BaseModel):
    days: list[CalendarDay]
    forecast: list[ForecastDay]


RecallCounts = dict[RecallState, int]


class StudyProgress(BaseModel):
    """Learning states per section of the word book (each a "book" or "chapter")."""

    all: RecallCounts
    kinds: dict[VocabKind, RecallCounts]
    cefr: dict[CefrFilter, RecallCounts]
    # Keyed by tag id; only tags that have words.
    tags: dict[int, RecallCounts]
    # Words with at least one scene, each counted once (the シーン別 tile).
    tagged: RecallCounts
    added_today: RecallCounts


class ExplainRequest(BaseModel):
    """The question as the learner saw it; the right answer is the server's."""

    quiz_type: QuizType
    prompt: Annotated[str, Field(min_length=1, max_length=1000)]
    hint: Annotated[str, Field(max_length=1000)] | None = None
    choices: Annotated[list[Annotated[str, Field(max_length=500)]], Field(max_length=8)] = []
    selected_answer: Annotated[str, Field(max_length=500)] | None = None


class ExplanationResponse(AnswerExplanation):
    # True when the explanation was saved earlier and the AI was not asked again.
    cached: bool
