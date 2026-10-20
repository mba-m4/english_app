import random
import re
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from typing import get_args
from zoneinfo import ZoneInfo

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.models import Expression, StudyItem, StudyLog
from app.schemas.entry import ExpressionRead
from app.schemas.study import (
    BoardCard,
    BoardResponse,
    CalendarDay,
    ForecastDay,
    QuizItem,
    QuizType,
    ReviewRequest,
    ReviewResponse,
    ReviewResult,
    SessionRequest,
    SessionResponse,
    StudyCalendar,
    StudyOverview,
    StudyStats,
    WeakExpression,
)
from app.services import settings_service
from app.services.answer_check import answers_match, phrase_core, straighten_quotes
from app.services.srs import (
    BoardColumn,
    MasteryStatus,
    SrsState,
    apply_review,
    board_column,
    mastery_status,
    quality_from,
    quality_from_self_grade,
    retention,
)
from app.services.tag_service import resolve_tags


def ensure_study_items(db: Session, today: date) -> list[StudyItem]:
    """Every expression is studied: create missing SRS rows, then return all of them."""
    missing = db.scalars(
        select(Expression).where(
            ~select(StudyItem.id).where(StudyItem.expression_id == Expression.id).exists()
        )
    ).all()
    for expression in missing:
        db.add(StudyItem(expression=expression, due_date=today))
    if missing:
        db.commit()
    return list(db.scalars(select(StudyItem).order_by(StudyItem.id)))


def status_of(item: StudyItem) -> MasteryStatus:
    return mastery_status(item.repetitions, item.interval_days)


def _with_tag(db: Session, items: list[StudyItem], tag_id: int | None) -> list[StudyItem]:
    if tag_id is None:
        return items
    resolve_tags(db, [tag_id])
    return [i for i in items if any(t.id == tag_id for t in i.expression.entry.tags)]


def get_overview(db: Session, today: date, tag_id: int | None = None) -> StudyOverview:
    all_items = ensure_study_items(db, today)
    items = _with_tag(db, all_items, tag_id)
    counts = dict.fromkeys(get_args(MasteryStatus), 0)
    for item in items:
        counts[status_of(item)] += 1
    due = sum(1 for i in items if status_of(i) != "new" and i.due_date <= today)
    # The daily goal counts every review, whatever the tag.
    reviews_today = sum(
        1 for item in all_items for log in item.logs if _local_date(log.answered_at) == today
    )
    app_settings = settings_service.get_settings(db)
    return StudyOverview(
        total=len(items),
        due_count=due,
        status_counts=counts,
        reviews_today=reviews_today,
        daily_goal=app_settings.daily_goal,
        time_limit_seconds=app_settings.time_limit_seconds,
    )


MAX_DISTRACTORS = 3
_rng = random.Random()


def _priority(item: StudyItem, today: date) -> tuple[int, date, int]:
    # Reviews that are due come first, then new items, then reviews not due yet.
    status = status_of(item)
    if status == "new":
        bucket = 1
    elif item.due_date <= today:
        bucket = 0
    else:
        bucket = 2
    return bucket, item.due_date, item.id


CLOZE_BLANK = "_____"


def cloze_of(english_text: str, examples: list[tuple[str, str]]) -> tuple[str, str] | None:
    """The first example with the expression blanked out, and its translation."""
    core = phrase_core(english_text)
    if not core:
        return None
    pattern = re.compile(rf"(?<!\w){re.escape(core)}(?!\w)", re.IGNORECASE)
    for sentence, translation in examples:
        blanked, found = pattern.subn(CLOZE_BLANK, straighten_quotes(sentence), count=1)
        if found:
            return blanked, translation
    return None


def _cloze_for(item: StudyItem) -> tuple[str, str] | None:
    expression = item.expression
    examples = [(e.english_sentence, e.japanese_translation) for e in expression.example_sentences]
    return cloze_of(expression.english_text, examples)


def answer_of(item: StudyItem, quiz_type: QuizType) -> str:
    expression = item.expression
    if quiz_type == "en_to_ja":
        return expression.entry.japanese_text
    if quiz_type == "cloze":
        return phrase_core(expression.english_text)
    return expression.english_text


def _quiz_item(item: StudyItem, quiz_type: QuizType, all_items: list[StudyItem]) -> QuizItem:
    entry = item.expression.entry
    answer = answer_of(item, quiz_type)
    if quiz_type in ("ja_to_en_input", "speaking", "flashcard"):
        return QuizItem(
            study_item_id=item.id,
            expression_id=item.expression_id,
            entry_id=entry.id,
            quiz_type=quiz_type,
            status=status_of(item),
            prompt=entry.japanese_text,
            choices=[],
            answer=answer if quiz_type == "flashcard" else None,
        )
    hint = None
    if quiz_type in ("ja_to_en", "cloze"):
        if quiz_type == "cloze":
            cloze = _cloze_for(item)
            assert cloze is not None, "build_session only asks items that have a cloze"
            prompt, hint = cloze
        else:
            prompt = entry.japanese_text
        # Every expression of the same entry is a valid answer, so none can be a distractor.
        own = {answer_of(i, quiz_type) for i in all_items if i.expression.entry_id == entry.id}
        pool = {
            answer_of(i, quiz_type)
            for i in all_items
            if i.expression.entry_id != entry.id and answer_of(i, quiz_type) not in own
        }
    else:
        prompt = item.expression.english_text
        pool = {
            i.expression.entry.japanese_text
            for i in all_items
            if i.expression.entry_id != entry.id and i.expression.entry.japanese_text != answer
        }
    distractors = _rng.sample(sorted(pool), min(MAX_DISTRACTORS, len(pool)))
    choices = [answer, *distractors]
    _rng.shuffle(choices)
    return QuizItem(
        study_item_id=item.id,
        expression_id=item.expression_id,
        entry_id=entry.id,
        quiz_type=quiz_type,
        status=status_of(item),
        prompt=prompt,
        choices=choices,
        hint=hint,
    )


def build_session(db: Session, request: SessionRequest, today: date) -> SessionResponse:
    items = ensure_study_items(db, today)
    candidates = [
        i
        for i in _with_tag(db, items, request.tag_id)
        if request.status in ("all", status_of(i))
        and (request.quiz_type != "cloze" or _cloze_for(i) is not None)
    ]
    candidates.sort(key=lambda i: _priority(i, today))
    return SessionResponse(
        items=[_quiz_item(i, request.quiz_type, items) for i in candidates[: request.limit]]
    )


class StudyItemNotFoundError(AppError):
    def __init__(self, study_item_id: int) -> None:
        super().__init__(
            status.HTTP_404_NOT_FOUND,
            "STUDY_ITEM_NOT_FOUND",
            "指定された学習項目が見つかりません",
            {"study_item_id": study_item_id},
        )


def review(db: Session, study_item_id: int, data: ReviewRequest, today: date) -> ReviewResponse:
    item = db.get(StudyItem, study_item_id)
    if item is None:
        raise StudyItemNotFoundError(study_item_id)
    answer = answer_of(item, data.quiz_type)
    result: ReviewResult
    if data.self_grade is not None:
        result = "incorrect" if data.self_grade == "again" else "correct"
    elif data.selected_answer is None:
        result = "skip"
    elif data.quiz_type in ("ja_to_en_input", "speaking"):
        # Any expression of the entry is a right translation of the prompt.
        expressions = item.expression.entry.expressions
        typed = data.selected_answer
        matched = any(answers_match(typed, e.english_text) for e in expressions)
        result = "correct" if matched else "incorrect"
    elif data.selected_answer == answer:
        result = "correct"
    else:
        result = "incorrect"

    state, due = apply_review(
        SrsState(item.interval_days, item.ease_factor, item.repetitions),
        quality_from_self_grade(data.self_grade)
        if data.self_grade is not None
        else quality_from(result, data.response_time_ms),
        today,
    )
    item.interval_days, item.ease_factor, item.repetitions = (
        state.interval_days,
        state.ease_factor,
        state.repetitions,
    )
    item.due_date = due
    item.last_reviewed_at = datetime.now(UTC).replace(tzinfo=None)
    item.logs.append(
        StudyLog(result=result, quiz_type=data.quiz_type, response_time_ms=data.response_time_ms)
    )
    db.commit()
    return ReviewResponse(
        study_item_id=item.id,
        result=result,
        correct_answer=answer,
        interval_days=item.interval_days,
        due_date=item.due_date,
        status=status_of(item),
        entry_id=item.expression.entry_id,
        japanese_text=item.expression.entry.japanese_text,
        expression=ExpressionRead.model_validate(item.expression),
    )


WEAK_EXPRESSION_LIMIT = 5


def _local_date(utc_naive: datetime) -> date:
    return utc_naive.replace(tzinfo=UTC).astimezone(ZoneInfo(settings.timezone)).date()


def _streak(days: set[date], today: date) -> int:
    # A streak survives until the end of today, so start from yesterday if today is empty.
    day = today if today in days else today - timedelta(days=1)
    streak = 0
    while day in days:
        streak += 1
        day -= timedelta(days=1)
    return streak


def get_stats(db: Session, today: date) -> StudyStats:
    items = ensure_study_items(db, today)
    logs = [log for item in items for log in item.logs]
    days = [_local_date(log.answered_at) for log in logs]
    correct = sum(1 for log in logs if log.result == "correct")
    misses = Counter(log.study_item_id for log in logs if log.result != "correct")
    by_id = {item.id: item for item in items}
    ranked = sorted(misses.items(), key=lambda kv: (-kv[1], kv[0]))[:WEAK_EXPRESSION_LIMIT]
    return StudyStats(
        total_reviews=len(logs),
        reviews_today=days.count(today),
        accuracy=correct / len(logs) if logs else None,
        streak_days=_streak(set(days), today),
        mastered_ratio=(
            sum(1 for i in items if status_of(i) == "mastered") / len(items) if items else 0.0
        ),
        weak_expressions=[
            WeakExpression(
                study_item_id=item_id,
                entry_id=by_id[item_id].expression.entry_id,
                english_text=by_id[item_id].expression.english_text,
                japanese_text=by_id[item_id].expression.entry.japanese_text,
                miss_count=count,
            )
            for item_id, count in ranked
        ],
    )


_COLUMN_RANK: dict[BoardColumn, int] = {"not_yet": 0, "learning": 1, "remembered": 2}


def _placement(item: StudyItem, today: date) -> tuple[BoardColumn, float | None]:
    if item.last_reviewed_at is None:
        return "not_yet", None
    days = (today - _local_date(item.last_reviewed_at)).days
    column = board_column(item.repetitions, item.interval_days, days)
    return column, retention(item.interval_days, days)


def _strength(column: BoardColumn, recall: float | None) -> tuple[int, float]:
    return _COLUMN_RANK[column], -1.0 if recall is None else recall


def get_board(
    db: Session, today: date, entry_type: str | None = None, tag_id: int | None = None
) -> BoardResponse:
    # Each entry is placed by its best-remembered expression: knowing any one way to say
    # it is enough. Within a column the weakest recall comes first, never-studied before all.
    placed: dict[int, tuple[StudyItem, BoardColumn, float | None]] = {}
    for item in _with_tag(db, ensure_study_items(db, today), tag_id):
        if entry_type is not None and item.expression.entry.type != entry_type:
            continue
        column, recall = _placement(item, today)
        current = placed.get(item.expression.entry_id)
        if current is None or _strength(column, recall) > _strength(current[1], current[2]):
            placed[item.expression.entry_id] = (item, column, recall)

    columns: dict[BoardColumn, list[BoardCard]] = {c: [] for c in _COLUMN_RANK}
    for item, column, recall in sorted(
        placed.values(),
        key=lambda p: (-1.0 if p[2] is None else p[2], p[0].expression.entry_id),
    ):
        entry = item.expression.entry
        columns[column].append(
            BoardCard(
                entry_id=entry.id,
                type=entry.type,  # type: ignore[arg-type]
                japanese_text=entry.japanese_text,
                english_text=item.expression.english_text,
                expression_count=len(entry.expressions),
                retention=recall,
                due_date=None if item.last_reviewed_at is None else item.due_date,
            )
        )
    return BoardResponse(columns=columns)


CALENDAR_DAYS = 84  # twelve weeks, so the heatmap is a whole number of weeks
FORECAST_DAYS = 14


def get_calendar(db: Session, today: date) -> StudyCalendar:
    items = ensure_study_items(db, today)
    reviews = Counter(_local_date(log.answered_at) for item in items for log in item.logs)
    # Overdue reviews are due today; never-studied items are not scheduled yet.
    due = Counter(max(item.due_date, today) for item in items if item.last_reviewed_at is not None)
    first = today - timedelta(days=CALENDAR_DAYS - 1)
    return StudyCalendar(
        days=[
            CalendarDay(date=day, reviews=reviews[day])
            for day in (first + timedelta(days=n) for n in range(CALENDAR_DAYS))
        ],
        forecast=[
            ForecastDay(date=day, due=due[day])
            for day in (today + timedelta(days=n) for n in range(FORECAST_DAYS))
        ],
    )
