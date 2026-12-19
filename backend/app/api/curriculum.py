from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.entries import DbSession
from app.schemas.curriculum import (
    Course,
    LessonIn,
    LessonMove,
    LessonNote,
    LessonRead,
    LessonUpdate,
    ReadMark,
    SyllabusRead,
)
from app.services import curriculum_service

router = APIRouter(prefix="/api/curriculum", tags=["curriculum"])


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
def mark_read(lesson_id: int, mark: ReadMark, db: DbSession) -> LessonRead:
    return curriculum_service.set_read(db, lesson_id, mark.read)
