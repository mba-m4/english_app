"""Check questions for lessons: written by Claude, answered here, asked again until they stick."""

import json
import re
from collections import Counter
from datetime import date, timedelta

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import DiaryCorrection, Exercise, ExerciseAttempt, IeltsEssay, Lesson
from app.schemas.curriculum import (
    AttemptResult,
    DueExercise,
    ExerciseIn,
    ExerciseRead,
    ExerciseUpdate,
    ExerciseWithAnswers,
    WeakPoint,
)
from app.services import curriculum_service

# Days until an exercise comes back after each right answer in a row; a miss starts over.
INTERVALS = (1, 3, 7, 14, 30, 60)


class ExerciseNotFoundError(AppError):
    def __init__(self) -> None:
        super().__init__(
            status.HTTP_404_NOT_FOUND, "EXERCISE_NOT_FOUND", "指定された問題が見つかりません"
        )


def normalize(answer: str) -> str:
    """Compare answers ignoring case, curly quotes, spacing and the closing full stop."""
    text = answer.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([.,!?;:])", r"\1", text)
    return text.rstrip(".!?").strip().lower()


def _read(exercise: Exercise) -> ExerciseRead:
    return ExerciseRead(
        id=exercise.id,
        lesson_id=exercise.lesson_id,
        kind=exercise.kind,  # type: ignore[arg-type]
        prompt=exercise.prompt,
        choices=json.loads(exercise.choices),
        origin=exercise.origin,
        due_on=exercise.due_on,
    )


def _exercise(db: Session, exercise_id: int) -> Exercise:
    exercise = db.get(Exercise, exercise_id)
    if exercise is None:
        raise ExerciseNotFoundError()
    return exercise


def add(db: Session, lesson_id: int, exercises: list[ExerciseIn]) -> list[ExerciseRead]:
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise curriculum_service.CurriculumNotFoundError("講義")
    start = len(lesson.exercises)
    rows = [
        Exercise(
            kind=e.kind,
            prompt=e.prompt,
            choices=json.dumps(e.choices, ensure_ascii=False),
            answers=json.dumps(e.answers, ensure_ascii=False),
            explanation=e.explanation,
            origin=e.origin,
            position=start + i,
        )
        for i, e in enumerate(exercises)
    ]
    lesson.exercises.extend(rows)
    db.commit()
    return [_read(row) for row in rows]


def for_lesson(db: Session, lesson_id: int, with_answers: bool) -> list[ExerciseRead]:
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise curriculum_service.CurriculumNotFoundError("講義")
    if not with_answers:
        return [_read(e) for e in lesson.exercises]
    return [
        ExerciseWithAnswers(
            **_read(e).model_dump(),
            answers=json.loads(e.answers),
            explanation=e.explanation,
        )
        for e in lesson.exercises
    ]


def answer(db: Session, exercise_id: int, given: str, today: date) -> AttemptResult:
    exercise = _exercise(db, exercise_id)
    answers: list[str] = json.loads(exercise.answers)
    correct = normalize(given) in {normalize(a) for a in answers}
    if correct:
        step = next((i for i, d in enumerate(INTERVALS) if d > exercise.interval_days), None)
        exercise.interval_days = INTERVALS[step] if step is not None else INTERVALS[-1]
        exercise.due_on = today + timedelta(days=exercise.interval_days)
    else:
        exercise.interval_days = 0
        exercise.due_on = today + timedelta(days=1)
    exercise.attempts.append(ExerciseAttempt(answer=given, correct=correct, answered_on=today))
    db.commit()
    return AttemptResult(
        correct=correct,
        answers=answers,
        explanation=exercise.explanation,
        due_on=exercise.due_on,
    )


def due(db: Session, on: date, limit: int) -> list[DueExercise]:
    """Exercises answered before and due again by this day, the longest-waiting first."""
    exercises = list(
        db.scalars(
            select(Exercise)
            .where(Exercise.due_on.is_not(None), Exercise.due_on <= on)
            .order_by(Exercise.due_on, Exercise.id)
            .limit(limit)
        )
    )
    refs = curriculum_service.lesson_refs(db, {e.lesson_id for e in exercises})
    return [
        DueExercise(**_read(e).model_dump(), lesson=refs[e.lesson_id])
        for e in exercises
        if e.lesson_id in refs
    ]


def update(db: Session, exercise_id: int, data: ExerciseUpdate) -> ExerciseRead:
    exercise = _exercise(db, exercise_id)
    changes = data.model_dump(exclude_none=True)
    for name in ("choices", "answers"):
        if name in changes:
            changes[name] = json.dumps(changes[name], ensure_ascii=False)
    for name, value in changes.items():
        setattr(exercise, name, value)
    db.commit()
    return _read(exercise)


def delete(db: Session, exercise_id: int) -> None:
    db.delete(_exercise(db, exercise_id))
    db.commit()


def weak_points(db: Session) -> list[WeakPoint]:
    """Lessons by how often they go wrong: missed exercises and fixes in diaries and essays."""
    attempts: Counter[int] = Counter()
    misses: Counter[int] = Counter()
    rows = db.execute(
        select(Exercise.lesson_id, ExerciseAttempt.correct).join(
            ExerciseAttempt, ExerciseAttempt.exercise_id == Exercise.id
        )
    )
    for lesson_id, correct in rows:
        attempts[lesson_id] += 1
        if not correct:
            misses[lesson_id] += 1
    corrections: Counter[int] = Counter(
        db.scalars(select(DiaryCorrection.lesson_id).where(DiaryCorrection.lesson_id.is_not(None)))
    )
    for feedback in db.scalars(select(IeltsEssay.feedback).where(IeltsEssay.feedback.is_not(None))):
        for c in json.loads(feedback or "{}").get("corrections", []):
            if c.get("lesson_id"):
                corrections[c["lesson_id"]] += 1
    ids = set(attempts) | set(corrections)
    refs = curriculum_service.lesson_refs(db, ids)
    points = [
        WeakPoint(
            lesson=refs[i],
            attempts=attempts[i],
            misses=misses[i],
            corrections=corrections[i],
        )
        for i in ids
        if i in refs
    ]
    return sorted(points, key=lambda p: (-(p.misses + p.corrections), p.lesson.id))
