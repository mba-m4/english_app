from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.entries import DbSession
from app.core.clock import get_today
from app.schemas.curriculum import (
    AttemptIn,
    AttemptResult,
    Course,
    DueExercise,
    ExerciseIn,
    ExerciseRead,
    ExerciseUpdate,
    ExerciseWithAnswers,
    LessonIn,
    LessonMove,
    LessonNote,
    LessonRead,
    LessonUpdate,
    ReadMark,
    SyllabusRead,
    WeakPoint,
)
from app.services import curriculum_service, exercise_service

router = APIRouter(prefix="/api/curriculum", tags=["curriculum"])

Today = Annotated[date, Depends(get_today)]


@router.get("/courses/{course}", response_model=SyllabusRead)
def get_syllabus(course: Course, db: DbSession) -> SyllabusRead:
    """The course's chapters and lesson slots in order (laid out on first look)."""
    return curriculum_service.syllabus(db, course)


@router.get("/lessons", response_model=list[LessonRead])
def list_lessons(
    db: DbSession,
    course: Course,
    written: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[LessonRead]:
    """Lessons in course order; written=false gives the next empty slots to fill."""
    return curriculum_service.list_lessons(db, course, written, limit)


@router.get("/lessons/{lesson_id}", response_model=LessonRead)
def get_lesson(lesson_id: int, db: DbSession) -> LessonRead:
    return curriculum_service.get_lesson(db, lesson_id)


@router.post(
    "/chapters/{chapter_id}/lessons", response_model=LessonRead, status_code=status.HTTP_201_CREATED
)
def add_lesson(chapter_id: int, data: LessonIn, db: DbSession) -> LessonRead:
    return curriculum_service.add_lesson(db, chapter_id, data)


@router.patch("/lessons/{lesson_id}", response_model=LessonRead)
def update_lesson(lesson_id: int, data: LessonUpdate, db: DbSession) -> LessonRead:
    """Rename a slot, or write (or rewrite) the lesson's body."""
    return curriculum_service.update_lesson(db, lesson_id, data)


@router.post("/lessons/{lesson_id}/move", response_model=LessonRead)
def move_lesson(lesson_id: int, data: LessonMove, db: DbSession) -> LessonRead:
    return curriculum_service.move_lesson(db, lesson_id, data)


@router.delete("/lessons/{lesson_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lesson(lesson_id: int, db: DbSession) -> None:
    curriculum_service.delete_lesson(db, lesson_id)


@router.post("/lessons/{lesson_id}/notes", response_model=LessonRead)
def add_note(lesson_id: int, note: LessonNote, db: DbSession) -> LessonRead:
    """Keep a question asked while reading, with its answer, under the lesson."""
    return curriculum_service.add_note(db, lesson_id, note)


@router.put("/lessons/{lesson_id}/read", response_model=LessonRead)
def mark_read(lesson_id: int, mark: ReadMark, db: DbSession, today: Today) -> LessonRead:
    return curriculum_service.set_read(db, lesson_id, mark.read, today)


@router.post(
    "/lessons/{lesson_id}/exercises",
    response_model=list[ExerciseRead],
    status_code=status.HTTP_201_CREATED,
)
def add_exercises(lesson_id: int, data: list[ExerciseIn], db: DbSession) -> list[ExerciseRead]:
    """Check questions Claude wrote for the lesson (through the MCP server)."""
    return exercise_service.add(db, lesson_id, data)


@router.get(
    "/lessons/{lesson_id}/exercises",
    response_model=list[ExerciseWithAnswers] | list[ExerciseRead],
)
def lesson_exercises(
    lesson_id: int, db: DbSession, with_answers: bool = False
) -> list[ExerciseRead]:
    """The lesson's questions; answers only when asked for (Claude reviewing them)."""
    return exercise_service.for_lesson(db, lesson_id, with_answers)


@router.get("/exercises/due", response_model=list[DueExercise])
def due_exercises(
    db: DbSession,
    today: Today,
    on: date | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[DueExercise]:
    """Exercises answered before that are due again (today unless another day is given)."""
    return exercise_service.due(db, on or today, limit)


@router.post("/exercises/{exercise_id}/attempts", response_model=AttemptResult)
def answer_exercise(
    exercise_id: int, data: AttemptIn, db: DbSession, today: Today
) -> AttemptResult:
    return exercise_service.answer(db, exercise_id, data.answer, today)


@router.patch("/exercises/{exercise_id}", response_model=ExerciseRead)
def update_exercise(exercise_id: int, data: ExerciseUpdate, db: DbSession) -> ExerciseRead:
    return exercise_service.update(db, exercise_id, data)


@router.delete("/exercises/{exercise_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_exercise(exercise_id: int, db: DbSession) -> None:
    exercise_service.delete(db, exercise_id)


@router.get("/weak-points", response_model=list[WeakPoint])
def weak_points(db: DbSession) -> list[WeakPoint]:
    """Lessons by how often they go wrong, for Claude to decide what to work on."""
    return exercise_service.weak_points(db)
