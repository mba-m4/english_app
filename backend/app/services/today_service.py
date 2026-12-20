"""Today's menu: what to do today, in order, built from the records (no AI)."""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import DiaryEntry, ExerciseAttempt, IeltsEssay, Lesson
from app.schemas.curriculum import Course
from app.schemas.today import TodayItem, TodayKey, TodayMenu
from app.services import (
    curriculum_service,
    exercise_service,
    ielts_service,
    review_service,
    study_service,
)
from app.services.study_service import _local_date

# One plan for every day (the learner studies all of it daily, so there is no size setting).
WORDS = 40  # words to study (reviews first, then new ones)
LESSONS = 2  # grammar lessons to read
IELTS_LESSONS = 1  # IELTS lessons to read (the parts in syllabus order)
TOPIC_WORDS = 15  # new IELTS topic words
DIARY_DAYS = {0, 2, 4}  # Monday, Wednesday, Friday; Sunday is the weekly review with Claude


def _words(db: Session, today: date) -> TodayItem | None:
    overview = study_service.get_overview(db, today)
    target = WORDS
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
        minutes=15,
        to="/study?start=today",  # the test starts at once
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


@dataclass(frozen=True)
class _Course:
    course: Course
    key: TodayKey
    title: str
    count: int  # lessons a day
    ask: str  # what to ask Claude Desktop while the next slot is empty


GRAMMAR = _Course("grammar", "lesson", "英文法", LESSONS, "英文法の講義を作って")
IELTS = _Course("ielts", "ielts_lesson", "IELTS 講義", IELTS_LESSONS, "IELTS の講義を作って")


def _lessons(db: Session, today: date, course: _Course) -> list[TodayItem]:
    """The lessons read today, then the next ones (written first, then empty slots)."""
    chapters = curriculum_service.syllabus(db, course.course).chapters
    placed = [(chapter, lesson) for chapter in chapters for lesson in chapter.lessons]
    rows = db.execute(select(Lesson.id, Lesson.read_on).where(Lesson.read_on.is_not(None)))
    read_on = {lesson_id: day for lesson_id, day in rows}
    read_today = [p for p in placed if read_on.get(p[1].id) == today]
    upcoming = [p for p in placed if p[1].written and not p[1].read]
    upcoming += [p for p in placed if not p[1].written]
    chosen = (read_today + upcoming)[: max(course.count, len(read_today))]
    return [
        TodayItem(
            key=course.key,
            title=course.title,
            detail=f"{chapter.label} {lesson.label} {lesson.title}",
            minutes=10,
            to=f"/lessons/{lesson.id}",
            done=(chapter, lesson) in read_today,
            hint=None
            if lesson.written
            else f"Claude Desktop で「{course.ask}」と頼むと、この講義が書かれます",
        )
        for chapter, lesson in chosen
    ]


def _topic_words(db: Session, today: date) -> TodayItem | None:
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
    planned = min(topic.new_count + done_today, TOPIC_WORDS)
    return TodayItem(
        key="ielts_vocab",
        title="IELTS 語彙",
        detail=f"「{topic.name}」の新しい単語 {planned}語",
        minutes=8,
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


def _diary(db: Session, today: date) -> TodayItem | None:
    if today.weekday() not in DIARY_DAYS:
        return None
    written = db.scalar(select(DiaryEntry.id).where(DiaryEntry.written_on == today).limit(1))
    return TodayItem(
        key="diary",
        title="英語日記",
        detail="今日のことを英語で書いて、Claude Desktop で添削",
        minutes=15,
        to="/diary",
        done=written is not None,
        hint="Claude Desktop に英語で日記を書いて「添削して」と頼みます",
    )


ASK_FOR_PROMPTS = (
    "Claude Desktop で「Task 2 のお題を5つ作って」と頼むと、まだ書いていないお題が入ります"
)


def _essay(db: Session, today: date) -> TodayItem | None:
    """Writing Task 2 every day: one essay on a prompt not written yet."""
    handed_in = db.scalar(select(IeltsEssay.id).where(IeltsEssay.submitted_on == today).limit(1))
    fresh = [p for p in ielts_service.list_prompts(db, "writing_task2") if p.essay_count == 0]
    return TodayItem(
        key="essay",
        title="IELTS Writing Task 2",
        detail="お題を1つ選んで40分で書く",
        minutes=40,
        to="/ielts/writing_task2",
        done=handed_in is not None,
        hint=None if fresh or handed_in is not None else ASK_FOR_PROMPTS,
    )


def menu(db: Session, today: date) -> TodayMenu:
    """Words, grammar review, lessons (grammar, then IELTS), IELTS words, the diary, Task 2,
    then the weekly review."""
    items = [item for item in (_words(db, today), _grammar_review(db, today)) if item is not None]
    items += _lessons(db, today, GRAMMAR) + _lessons(db, today, IELTS)
    for item in (_topic_words(db, today), _diary(db, today), _essay(db, today), _review(db, today)):
        if item is not None:
            items.append(item)
    return TodayMenu(total_minutes=sum(i.minutes for i in items), items=items)
