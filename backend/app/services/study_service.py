import json
import random
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import get_args
from zoneinfo import ZoneInfo

from fastapi import status
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.clock import added_since, local_midnight_utc
from app.core.config import settings
from app.core.errors import AppError
from app.models import QuizExplanation, StudyItem, StudyLog, VocabItem
from app.models.vocab import CEFR_LEVELS, VOCAB_KINDS
from app.schemas.study import (
    BoardCard,
    BoardResponse,
    CalendarDay,
    ExplainRequest,
    ExplanationResponse,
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
    StudyProgress,
    StudyStats,
    WeakWord,
)
from app.schemas.vocab import CefrFilter, VocabKind
from app.services import settings_service, vocab_service
from app.services.ai_service import QuizQuestion, explain_answer
from app.services.answer_check import answers_match
from app.services.cloze import cloze_of
from app.services.distractors import Option, pick_distractors
from app.services.llm.base import LlmClient
from app.services.srs import (
    DEFAULT_EASE_FACTOR,
    REMEMBERED_INTERVAL_DAYS,
    RecallState,
    SrsState,
    apply_review,
    quality_from,
    quality_from_self_grade,
    recall_state,
    retention,
)
from app.services.tag_service import resolve_tags


def ensure_study_items(db: Session, today: date) -> list[StudyItem]:
    """Every word and idiom is studied: create missing SRS rows, then return all of them."""
    missing = db.scalars(
        select(VocabItem).where(
            ~select(StudyItem.id).where(StudyItem.vocab_item_id == VocabItem.id).exists()
        )
    ).all()
    for vocab in missing:
        db.add(StudyItem(vocab_item=vocab, due_date=today))
    if missing:
        db.commit()
    return list(db.scalars(select(StudyItem).order_by(StudyItem.id)))


def _days_since_review(item: StudyItem, today: date) -> int | None:
    if item.last_reviewed_at is None:
        return None
    return (today - _local_date(item.last_reviewed_at)).days


def status_of(item: StudyItem, today: date) -> RecallState:
    return recall_state(item.repetitions, item.interval_days, _days_since_review(item, today))


@dataclass(frozen=True)
class Slice:
    """The part of the word book being studied, as chosen on the home tiles."""

    kind: VocabKind | None = None
    cefr: CefrFilter | None = None
    tag_id: int | None = None
    # Only words registered at or after this naive-UTC time ("today", "this week").
    since: datetime | None = None

    def keep(self, db: Session, items: list[StudyItem]) -> list[StudyItem]:
        if self.tag_id is not None:
            resolve_tags(db, [self.tag_id])
        return [i for i in items if self._matches(i.vocab_item)]

    def _matches(self, vocab: VocabItem) -> bool:
        if self.kind is not None and vocab.kind != self.kind:
            return False
        if self.cefr is not None and vocab.cefr != (None if self.cefr == "none" else self.cefr):
            return False
        if self.since is not None and vocab.created_at < self.since:
            return False
        return self.tag_id is None or any(t.id == self.tag_id for t in vocab.tags)


def meanings_of(item: StudyItem) -> list[str]:
    return [m.meaning_ja for m in item.vocab_item.meanings]


def _studyable(item: StudyItem) -> bool:
    # A word can only be quizzed once it has a meaning (AI info or the user's edit).
    return bool(item.vocab_item.meanings)


def get_overview(db: Session, today: date, part: Slice | None = None) -> StudyOverview:
    all_items = ensure_study_items(db, today)
    items = [i for i in (part or Slice()).keep(db, all_items) if _studyable(i)]
    counts = dict.fromkeys(get_args(RecallState), 0)
    for item in items:
        counts[status_of(item, today)] += 1
    due = sum(1 for i in items if status_of(i, today) != "new" and i.due_date <= today)
    # The daily goal counts every review, whatever the slice.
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
        session_size=app_settings.session_size,
    )


MAX_DISTRACTORS = 3
_rng = random.Random()


def _bucket(item: StudyItem, today: date) -> int:
    # Reviews that are due come first, then new items, then reviews not due yet.
    if status_of(item, today) == "new":
        return 1
    return 0 if item.due_date <= today else 2


def _pick(candidates: list[StudyItem], limit: int, today: date) -> list[StudyItem]:
    """Which items a session asks, by bucket but at random inside one, in random order.

    Registration order must not leak into the session, or the learner can guess the
    next word from the last one."""
    keyed = [(_bucket(i, today), _rng.random(), i) for i in candidates]
    keyed.sort(key=lambda k: k[:2])
    picked = [i for *_, i in keyed[:limit]]
    _rng.shuffle(picked)
    return picked


MEANING_SEPARATOR = "／"


def _cloze_for(item: StudyItem) -> tuple[str, str] | None:
    """The word blanked in a translated phrase, else its example sentences, else a chat's."""
    vocab = item.vocab_item
    expressions = [o.expression for o in sorted(vocab.occurrences, key=lambda o: o.expression_id)]
    phrases = (
        [(e.english_text, e.entry.japanese_text) for e in expressions]
        + [
            (x.english_sentence, x.japanese_translation)
            for e in expressions
            for x in e.example_sentences
        ]
        + [(c.english_sentence, c.japanese_translation) for c in vocab.contexts]
    )
    return cloze_of(vocab.headword, phrases)


def _option(item: StudyItem, english: bool) -> Option:
    """The word as a choice: its headword, or its first meaning."""
    vocab = item.vocab_item
    meanings = vocab.meanings if english else vocab.meanings[:1]
    return Option(
        text=vocab.headword if english else meanings[0].meaning_ja,
        kind=vocab.kind,
        parts_of_speech=frozenset(m.part_of_speech for m in meanings if m.part_of_speech),
        cefr=vocab.cefr,
    )


# Of the wrong choices, this many at most are the AI's look-alikes; the rest come
# from the word book, so the answer cannot be told by being the odd one out.
MAX_LOOK_ALIKES = 2


def _look_alikes(item: StudyItem, english: bool, answer: str, own: set[str]) -> list[str]:
    """Up to MAX_LOOK_ALIKES of the AI's confusables, as English words or their meanings."""
    wrong = set()
    for c in json.loads(item.vocab_item.confusables or "[]"):
        # A look-alike meaning what the word means would be a second right answer.
        if c["meaning_ja"] in own:
            continue
        text = c["word"] if english else c["meaning_ja"]
        if text not in (answer, item.vocab_item.headword):
            wrong.add(text)
    return _rng.sample(sorted(wrong), min(MAX_LOOK_ALIKES, len(wrong)))


def answer_of(item: StudyItem, quiz_type: QuizType) -> str:
    if quiz_type == "en_to_ja":
        return meanings_of(item)[0]
    if quiz_type == "flashcard":
        return MEANING_SEPARATOR.join(meanings_of(item))
    return item.vocab_item.headword


def _quiz_item(
    item: StudyItem, quiz_type: QuizType, studyable: list[StudyItem], today: date
) -> QuizItem:
    vocab = item.vocab_item
    meanings = MEANING_SEPARATOR.join(meanings_of(item))
    answer = answer_of(item, quiz_type)

    example = _cloze_for(item) if quiz_type in ("ja_to_en", "ja_to_en_input", "speaking") else None

    def quiz(
        prompt: str, choices: list[str], answer: str | None = None, hint: str | None = None
    ) -> QuizItem:
        return QuizItem(
            study_item_id=item.id,
            vocab_id=vocab.id,
            quiz_type=quiz_type,
            status=status_of(item, today),
            prompt=prompt,
            choices=choices,
            answer=answer,
            hint=hint,
            example=example[0] if example else None,
            example_translation=example[1] if example else None,
            ipa=vocab.ipa or None,
        )

    if quiz_type in ("ja_to_en_input", "speaking"):
        return quiz(meanings, [])
    if quiz_type == "flashcard":
        return quiz(vocab.headword, [], answer=answer)

    hint = None
    # A word sharing a meaning with this one would be a second right answer.
    own = set(meanings_of(item))
    others = [i for i in studyable if i.id != item.id and not own & set(meanings_of(i))]
    english = quiz_type != "en_to_ja"
    if not english:
        prompt = vocab.headword
    elif quiz_type == "cloze":
        cloze = _cloze_for(item)
        assert cloze is not None, "build_session only asks items that have a cloze"
        prompt, hint = cloze
    else:
        prompt = meanings
    looks_alike = _look_alikes(item, english, answer, own)
    distractors = looks_alike + pick_distractors(
        _option(item, english),
        [o for o in (_option(i, english) for i in others) if o.text not in looks_alike],
        MAX_DISTRACTORS - len(looks_alike),
        _rng,
        english=english,
    )
    choices = [answer, *distractors]
    _rng.shuffle(choices)
    return quiz(prompt, choices, hint=hint)


def build_session(db: Session, request: SessionRequest, today: date) -> SessionResponse:
    studyable = [i for i in ensure_study_items(db, today) if _studyable(i)]
    part = Slice(request.kind, request.cefr, request.tag_id, added_since(request.added, today))
    candidates = [
        i
        for i in part.keep(db, studyable)
        if request.status in ("all", status_of(i, today))
        and (request.quiz_type != "cloze" or _cloze_for(i) is not None)
    ]
    return SessionResponse(
        items=[
            _quiz_item(i, request.quiz_type, studyable, today)
            for i in _pick(candidates, request.limit, today)
        ]
    )


class StudyItemNotFoundError(AppError):
    def __init__(self, study_item_id: int) -> None:
        super().__init__(
            status.HTTP_404_NOT_FOUND,
            "STUDY_ITEM_NOT_FOUND",
            "指定された学習項目が見つかりません",
            {"study_item_id": study_item_id},
        )


def _grade(item: StudyItem, quiz_type: QuizType, selected: str | None) -> ReviewResult:
    if selected is None:
        return "skip"
    if quiz_type in ("ja_to_en_input", "speaking"):
        right = answers_match(selected, item.vocab_item.headword)
    elif quiz_type == "en_to_ja":
        # Any meaning of the word is a right answer.
        right = selected in meanings_of(item)
    else:
        right = selected == answer_of(item, quiz_type)
    return "correct" if right else "incorrect"


def _get_study_item(db: Session, study_item_id: int) -> StudyItem:
    item = db.get(StudyItem, study_item_id)
    if item is None:
        raise StudyItemNotFoundError(study_item_id)
    return item


def explain(
    db: Session, llm: LlmClient, model: str, study_item_id: int, data: ExplainRequest
) -> ExplanationResponse:
    """The AI's explanation of a question, saved so the same answer is explained once."""
    item = _get_study_item(db, study_item_id)
    key = json.dumps([data.quiz_type, data.prompt, data.selected_answer], ensure_ascii=False)
    saved = db.scalars(
        select(QuizExplanation).where(
            QuizExplanation.vocab_item_id == item.vocab_item_id,
            QuizExplanation.question_key == key,
        )
    ).one_or_none()
    if saved is not None:
        return ExplanationResponse(**json.loads(saved.body), cached=True)

    vocab = item.vocab_item
    explanation = explain_answer(
        llm,
        QuizQuestion(
            quiz_type=data.quiz_type,
            prompt=data.prompt,
            hint=data.hint,
            choices=data.choices,
            answer=answer_of(item, data.quiz_type),
            selected=data.selected_answer,
            correct=_grade(item, data.quiz_type, data.selected_answer) == "correct",
            headword=vocab.headword,
            meanings=[
                f"{m.part_of_speech}: {m.meaning_ja}" if m.part_of_speech else m.meaning_ja
                for m in vocab.meanings
            ],
            cefr=vocab.cefr,
        ),
        model,
    )
    db.add(
        QuizExplanation(
            vocab_item_id=vocab.id,
            question_key=key,
            body=explanation.model_dump_json(),
            model=model,
        )
    )
    db.commit()
    return ExplanationResponse(**explanation.model_dump(), cached=False)


def review(db: Session, study_item_id: int, data: ReviewRequest, today: date) -> ReviewResponse:
    item = _get_study_item(db, study_item_id)
    answer = answer_of(item, data.quiz_type)
    result: ReviewResult
    if data.self_grade is not None:
        result = "incorrect" if data.self_grade == "again" else "correct"
    else:
        result = _grade(item, data.quiz_type, data.selected_answer)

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
        status=status_of(item, today),
        vocab=vocab_service.detail(db, item.vocab_item_id),
    )


WEAK_WORD_LIMIT = 5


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
    ranked = sorted(misses.items(), key=lambda kv: (-kv[1], kv[0]))[:WEAK_WORD_LIMIT]
    studyable = [i for i in items if _studyable(i)]
    return StudyStats(
        total_reviews=len(logs),
        reviews_today=days.count(today),
        accuracy=correct / len(logs) if logs else None,
        streak_days=_streak(set(days), today),
        mastered_ratio=(
            sum(1 for i in studyable if status_of(i, today) == "remembered") / len(studyable)
            if studyable
            else 0.0
        ),
        weak_words=[
            WeakWord(
                study_item_id=item_id,
                vocab_id=by_id[item_id].vocab_item_id,
                headword=by_id[item_id].vocab_item.headword,
                meaning_ja=next(iter(meanings_of(by_id[item_id])), None),
                miss_count=count,
            )
            for item_id, count in ranked
        ],
    )


def _placement(item: StudyItem, today: date) -> tuple[RecallState, float | None]:
    days = _days_since_review(item, today)
    if days is None:
        return "new", None
    return status_of(item, today), retention(item.interval_days, days)


def recall_of(db: Session, vocab_id: int, today: date) -> RecallState:
    """The board column of one word; a word not scheduled yet is new."""
    item = db.scalars(select(StudyItem).where(StudyItem.vocab_item_id == vocab_id)).one_or_none()
    return "new" if item is None else _placement(item, today)[0]


def get_board(db: Session, today: date, part: Slice | None = None) -> BoardResponse:
    """Every word of the slice by estimated recall; the weakest recall comes first in
    each column, never-studied before all."""
    columns: dict[RecallState, list[BoardCard]] = {c: [] for c in get_args(RecallState)}
    placed = [
        (i, *_placement(i, today))
        for i in (part or Slice()).keep(db, ensure_study_items(db, today))
    ]
    history = _answer_history(db)
    for item, column, recall in sorted(
        placed, key=lambda p: (-1.0 if p[2] is None else p[2], p[0].vocab_item_id)
    ):
        columns[column].append(_card(item, recall, *history.get(item.id, (None, 0))))
    return BoardResponse(columns=columns)


def _answer_history(db: Session) -> dict[int, tuple[date | None, int]]:
    """Per study item: the local day it was last answered, and how often it was missed."""
    rows = db.execute(
        select(
            StudyLog.study_item_id,
            func.max(StudyLog.answered_at),
            func.sum(case((StudyLog.result != "correct", 1), else_=0)),
        ).group_by(StudyLog.study_item_id)
    )
    return {item_id: (_local_date(last), int(misses or 0)) for item_id, last, misses in rows}


def _card(
    item: StudyItem, recall: float | None, last_studied: date | None = None, misses: int = 0
) -> BoardCard:
    vocab = item.vocab_item
    return BoardCard(
        vocab_id=vocab.id,
        kind=vocab.kind,  # type: ignore[arg-type]
        headword=vocab.headword,
        cefr=vocab.cefr,  # type: ignore[arg-type]
        meanings=meanings_of(item),
        retention=recall,
        due_date=None if item.last_reviewed_at is None else item.due_date,
        last_studied=last_studied,
        misses=misses,
        added_at=vocab.created_at,
    )


# Schedules that put a word in each column, as if the learner had answered that way.
_MOVED_INTERVALS: dict[RecallState, tuple[int, int]] = {  # (repetitions, interval_days)
    "forgotten": (0, 1),
    "learning": (2, 3),
    "remembered": (3, REMEMBERED_INTERVAL_DAYS),
}


def move_card(db: Session, vocab_id: int, state: RecallState, today: date) -> BoardCard:
    """Reschedule a word so it lands in the board column it was dropped on.

    No StudyLog is written: moving a card is not an answer, so stats and the daily
    goal are untouched, and the answer history is kept even when moved back to new.
    """
    vocab_service.get_item(db, vocab_id)
    ensure_study_items(db, today)
    item = db.scalars(select(StudyItem).where(StudyItem.vocab_item_id == vocab_id)).one()
    if state == "new":
        item.repetitions, item.interval_days, item.ease_factor = 0, 0, DEFAULT_EASE_FACTOR
        item.last_reviewed_at = None
        item.due_date = today
    else:
        repetitions, interval = _MOVED_INTERVALS[state]
        item.repetitions, item.interval_days = repetitions, interval
        # A forgotten word comes back in the next session; the others after their interval.
        item.due_date = today if state == "forgotten" else today + timedelta(days=interval)
        item.last_reviewed_at = local_midnight_utc(today)
    db.commit()
    _, recall = _placement(item, today)
    return _card(item, recall)


def _no_counts() -> dict[RecallState, int]:
    return dict.fromkeys(get_args(RecallState), 0)


def get_progress(db: Session, today: date) -> StudyProgress:
    """Every word's state, counted per home tile: whole book, kind, level, scene, today."""
    total = _no_counts()
    kinds = {kind: _no_counts() for kind in VOCAB_KINDS}
    cefr = {level: _no_counts() for level in [*CEFR_LEVELS, "none"]}
    tags: dict[int, dict[RecallState, int]] = {}
    tagged = _no_counts()
    added_today = _no_counts()
    since = added_since("today", today)
    for item in ensure_study_items(db, today):
        state = status_of(item, today)
        vocab = item.vocab_item
        total[state] += 1
        kinds[vocab.kind][state] += 1
        cefr[vocab.cefr or "none"][state] += 1
        for tag in vocab.tags:
            tags.setdefault(tag.id, _no_counts())[state] += 1
        if vocab.tags:
            tagged[state] += 1
        if since is not None and vocab.created_at >= since:
            added_today[state] += 1
    return StudyProgress(
        all=total,
        kinds=kinds,  # type: ignore[arg-type]
        cefr=cefr,  # type: ignore[arg-type]
        tags=tags,
        tagged=tagged,
        added_today=added_today,
    )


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
