"""Today's menu: what to do today, in order, built from the records (no AI)."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import DiaryEntry, ExerciseAttempt, IeltsEssay, Lesson
from app.schemas.today import TodayItem, TodayMenu
from app.services import (
    curriculum_service,
    exercise_service,
    ielts_service,
    review_service,
    settings_service,
    study_service,
)
from app.services.study_service import _local_date

# Per minutes a day: words to study, lessons to read, minutes the words take.
WORDS = {15: 10, 30: 20, 60: 40}
LESSONS = {15: 1, 30: 1, 60: 2}
WORD_MINUTES = {15: 5, 30: 8, 60: 15}
# New IELTS topic words a day.
TOPIC_WORDS = {15: 5, 30: 10, 60: 15}
# Weekday (Monday = 0) to the writing of the day; Sunday is the weekly review with Claude.
WRITING = {
    15: {},
    30: {0: "diary", 2: "diary", 4: "diary"},
    60: {0: "diary", 1: "essay", 2: "diary", 3: "essay", 4: "diary"},
}


def _words(db: Session, today: date, minutes: int) -> TodayItem | None:
    overview = study_service.get_overview(db, today)
    target = WORDS[minutes]
    review = min(overview.due_count, target)
    new = min(overview.status_counts["new"], target - review)
    planned = review + new
    if planned == 0 and overview.reviews_today == 0:
        return None
    parts = [f"期限の来た復習 {review}語" if review else "", f"新しい単語 {new}語" if new else ""]
    return TodayItem(
        key="words",
        title="単語",
        detail="・".join(p for p in parts if p) or "今日の分は終わりました",
        minutes=WORD_MINUTES[minutes],
        to="/study",
        done=overview.reviews_today >= planned,
    )


def _grammar_review(db: Session, today: date) -> TodayItem | None:
    due = len(exercise_service.due(db, today, 100))
    answered_today = db.scalar(
        select(ExerciseAttempt.id).where(ExerciseAttempt.answered_on == today).limit(1)
    )
    if due == 0 and answered_today is None:
        return None
    return TodayItem(
        key="grammar_review",
        title="文法の復習",
        detail=f"{due}問" if due else "今日の分は終わりました",
        minutes=max(3, min(due, 15)),
        to="/grammar/review",
        done=due == 0,
    )


def _lessons(db: Session, today: date, minutes: int) -> list[TodayItem]:
    """The lessons read today, then the next ones (written first, then empty slots)."""
    chapters = curriculum_service.syllabus(db, "grammar").chapters
    placed = [(chapter, lesson) for chapter in chapters for lesson in chapter.lessons]
    rows = db.execute(select(Lesson.id, Lesson.read_on).where(Lesson.read_on.is_not(None)))
    read_on = {lesson_id: day for lesson_id, day in rows}
    read_today = [p for p in placed if read_on.get(p[1].id) == today]
    upcoming = [p for p in placed if p[1].written and not p[1].read]
    upcoming += [p for p in placed if not p[1].written]
    chosen = (read_today + upcoming)[: max(LESSONS[minutes], len(read_today))]
    return [
        TodayItem(
            key="lesson",
            title="英文法",
            detail=f"{chapter.label} {lesson.label} {lesson.title}",
            minutes=10,
            to=f"/lessons/{lesson.id}",
            done=(chapter, lesson) in read_today,
            hint=None
            if lesson.written
            else "Claude Desktop で「英文法の講義を作って」と頼むと、この講義が書かれます",
        )
        for chapter, lesson in chosen
    ]


def _topic_words(db: Session, today: date, minutes: int) -> TodayItem | None:
    """New words of one IELTS topic, a different topic each day."""
    topics = ielts_service.topics(db, today)
    if not any(t.count for t in topics):
        return TodayItem(
            key="ielts_vocab",
            title="IELTS 語彙",
            detail="話題別（教育・環境・技術など）の語彙",
            minutes=5,
            to="/vocab/ielts",
            done=False,
            hint="Claude Desktop で「IELTS の語彙を用意して」と頼むと、話題ごとに単語が入ります",
        )
    items = study_service.ensure_study_items(db, today)
    studied_today = {
        i.vocab_item_id
        for i in items
        if i.last_reviewed_at and _local_date(i.last_reviewed_at) == today
    }
    candidates = [
        (t, sum(1 for w in t.words if w.id in studied_today))
        for t in topics
        if t.new_count or any(w.id in studied_today for w in t.words)
    ]
    if not candidates:
        return None
    topic, done_today = candidates[today.toordinal() % len(candidates)]
    planned = min(topic.new_count + done_today, TOPIC_WORDS[minutes])
    return TodayItem(
        key="ielts_vocab",
        title="IELTS 語彙",
        detail=f"「{topic.name}」の新しい単語 {planned}語",
        minutes=5 if minutes == 15 else 8,
        to=f"/study?tag_id={topic.id}",
        done=done_today >= planned,
    )


def _review(db: Session, today: date) -> TodayItem | None:
    """Sunday's weekly review; a missed one stays the next week if that week was studied."""
    week = review_service.target_week(today)
    done = review_service.find(db, week)
    sunday = today.weekday() == 6
    if not sunday and (done is not None or not review_service.studied_in(db, week)):
        return None
    return TodayItem(
        key="review",
        title="今週の振り返り" if sunday else "先週の振り返り",
        detail=f"来週の重点: {done.focus}"
        if done is not None and done.focus
        else "弱点を確かめて、来週の重点を決める",
        minutes=10,
        to=None,
        done=done is not None,
        hint="Claude Desktop で「今週の振り返りをして」と頼みます",
    )


def _writing(db: Session, today: date, minutes: int) -> TodayItem | None:
    kind = WRITING[minutes].get(today.weekday())
    if kind == "diary":
        written = db.scalar(select(DiaryEntry.id).where(DiaryEntry.written_on == today).limit(1))
        return TodayItem(
            key="diary",
            title="英語日記",
            detail="今日のことを英語で書いて、Claude Desktop で添削",
            minutes=15 if minutes == 60 else 10,
            to="/diary",
            done=written is not None,
            hint="Claude Desktop に英語で日記を書いて「添削して」と頼みます",
        )
    if kind == "essay":
        submitted = [
            e for e in db.scalars(select(IeltsEssay.submitted_at)) if _local_date(e) == today
        ]
        return TodayItem(
            key="essay",
            title="IELTS Writing Task 2",
            detail="お題を1つ選んで40分で書く",
            minutes=40,
            to="/ielts/writing_task2",
            done=bool(submitted),
        )
    return None


def menu(db: Session, today: date) -> TodayMenu:
    minutes = settings_service.get_settings(db).daily_minutes
    items = [
        item
        for item in (_words(db, today, minutes), _grammar_review(db, today))
        if item is not None
    ]
    items += _lessons(db, today, minutes)
    topic_words = _topic_words(db, today, minutes)
    if topic_words is not None:
        items.append(topic_words)
    for extra in (_writing(db, today, minutes), _review(db, today)):
        if extra is not None:
            items.append(extra)
    return TodayMenu(minutes=minutes, total_minutes=sum(i.minutes for i in items), items=items)
