"""Courses as a syllabus of lesson slots, numbered by their order, filled in by Claude."""

from dataclasses import dataclass
from datetime import date

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.data.curriculum import GRAMMAR_SYLLABUS, IELTS_SYLLABUS, PERSONAL_CHAPTER
from app.models import CurriculumChapter, Lesson
from app.schemas.curriculum import (
    ChapterRead,
    Course,
    LessonIn,
    LessonMove,
    LessonNote,
    LessonRead,
    LessonRef,
    LessonSummary,
    LessonUpdate,
    SyllabusRead,
)

PERSONAL_KEY = "personal"


class CurriculumNotFoundError(AppError):
    def __init__(self, what: str) -> None:
        super().__init__(
            status.HTTP_404_NOT_FOUND, "CURRICULUM_NOT_FOUND", f"指定された{what}が見つかりません"
        )


class CurriculumConflictError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(status.HTTP_409_CONFLICT, "CURRICULUM_CONFLICT", message)


def _seed(db: Session, course: Course) -> None:
    if course == "grammar":
        for i, (title, lessons) in enumerate(GRAMMAR_SYLLABUS):
            chapter = CurriculumChapter(course=course, title=title, position=i)
            chapter.lessons = [
                Lesson(title=t, cefr=cefr, focus=focus, position=j)
                for j, (t, cefr, focus) in enumerate(lessons)
            ]
            db.add(chapter)
        db.add(
            CurriculumChapter(
                course=course,
                key=PERSONAL_KEY,
                title=PERSONAL_CHAPTER,
                position=len(GRAMMAR_SYLLABUS),
            )
        )
    else:
        for i, (key, title, slots) in enumerate(IELTS_SYLLABUS):
            chapter = CurriculumChapter(course=course, key=key, title=title, position=i)
            chapter.lessons = [
                Lesson(title=t, cefr=cefr, position=j) for j, (t, cefr) in enumerate(slots)
            ]
            db.add(chapter)
    db.commit()


def _chapters(db: Session, course: Course) -> list[CurriculumChapter]:
    """The course's chapters in order, laid out from the syllabus on first use."""
    query = (
        select(CurriculumChapter)
        .where(CurriculumChapter.course == course)
        .order_by(CurriculumChapter.position, CurriculumChapter.id)
    )
    chapters = list(db.scalars(query))
    if not chapters:
        _seed(db, course)
        chapters = list(db.scalars(query))
    return chapters


@dataclass
class _Place:
    chapter_label: str
    number: str  # "3."


def _numbering(chapters: list[CurriculumChapter]) -> tuple[dict[int, str], dict[int, _Place]]:
    """Chapter labels and each lesson's number: grammar numbers run through its chapters."""
    chapter_labels: dict[int, str] = {}
    places: dict[int, _Place] = {}
    running = 0
    numbered = 0
    for chapter in chapters:
        if chapter.key == PERSONAL_KEY or chapter.course == "ielts":
            chapter_labels[chapter.id] = chapter.title
            for i, lesson in enumerate(chapter.lessons, start=1):
                places[lesson.id] = _Place(chapter.title, f"{i}.")
            continue
        numbered += 1
        chapter_labels[chapter.id] = f"第{numbered}章"
        for lesson in chapter.lessons:
            running += 1
            places[lesson.id] = _Place(chapter_labels[chapter.id], f"{running}.")
    return chapter_labels, places


def _summary(lesson: Lesson, place: _Place) -> LessonSummary:
    return LessonSummary(
        id=lesson.id,
        label=place.number,
        title=lesson.title,
        cefr=lesson.cefr,
        focus=lesson.focus,
        written=lesson.body is not None,
        read=lesson.read_on is not None,
    )


def syllabus(db: Session, course: Course) -> SyllabusRead:
    chapters = _chapters(db, course)
    labels, places = _numbering(chapters)
    return SyllabusRead(
        course=course,
        chapters=[
            ChapterRead(
                id=c.id,
                key=c.key,
                label=labels[c.id],
                title=c.title,
                personal=c.key == PERSONAL_KEY,
                lessons=[_summary(lesson, places[lesson.id]) for lesson in c.lessons],
            )
            for c in chapters
        ],
    )


def _lesson(db: Session, lesson_id: int) -> Lesson:
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise CurriculumNotFoundError("講義")
    return lesson


def _read(db: Session, lesson: Lesson) -> LessonRead:
    course: Course = lesson.chapter.course  # type: ignore[assignment]
    chapters = _chapters(db, course)
    _, places = _numbering(chapters)
    order = [x.id for c in chapters for x in c.lessons]
    i = order.index(lesson.id)
    place = places[lesson.id]
    return LessonRead(
        id=lesson.id,
        course=course,
        chapter_id=lesson.chapter_id,
        chapter_key=lesson.chapter.key,
        chapter_title=lesson.chapter.title,
        label=f"{place.chapter_label} {place.number}",
        title=lesson.title,
        cefr=lesson.cefr,
        goal=lesson.goal,
        focus=lesson.focus,
        body=lesson.body,
        notes=lesson.notes,
        read=lesson.read_on is not None,
        updated_at=lesson.updated_at,
        exercise_count=len(lesson.exercises),
        prev_id=order[i - 1] if i > 0 else None,
        next_id=order[i + 1] if i + 1 < len(order) else None,
    )


def get_lesson(db: Session, lesson_id: int) -> LessonRead:
    return _read(db, _lesson(db, lesson_id))


def list_lessons(db: Session, course: Course, written: bool | None, limit: int) -> list[LessonRead]:
    """Lessons in course order; written=False gives the next empty slots to fill."""
    lessons = [x for c in _chapters(db, course) for x in c.lessons]
    if written is not None:
        lessons = [x for x in lessons if (x.body is not None) == written]
    return [_read(db, x) for x in lessons[:limit]]


def _renumber(chapter: CurriculumChapter, lessons: list[Lesson]) -> None:
    for i, lesson in enumerate(lessons):
        lesson.position = i
    chapter.lessons = lessons


def add_lesson(db: Session, chapter_id: int, data: LessonIn) -> LessonRead:
    chapter = db.get(CurriculumChapter, chapter_id)
    if chapter is None:
        raise CurriculumNotFoundError("章")
    lessons = list(chapter.lessons)
    at = len(lessons)
    if data.after_lesson_id is not None:
        ids = [x.id for x in lessons]
        if data.after_lesson_id not in ids:
            raise CurriculumConflictError("after_lesson_id がこの章の講義ではありません")
        at = ids.index(data.after_lesson_id) + 1
    lesson = Lesson(title=data.title, cefr=data.cefr, goal=data.goal, focus=data.focus, position=at)
    lessons.insert(at, lesson)
    _renumber(chapter, lessons)
    db.commit()
    return _read(db, lesson)


def update_lesson(db: Session, lesson_id: int, data: LessonUpdate) -> LessonRead:
    lesson = _lesson(db, lesson_id)
    for name, value in data.model_dump(exclude_unset=True).items():
        if value is not None or name == "cefr":
            setattr(lesson, name, value)
    db.commit()
    return _read(db, lesson)


def move_lesson(db: Session, lesson_id: int, data: LessonMove) -> LessonRead:
    lesson = _lesson(db, lesson_id)
    source = lesson.chapter
    target = source
    if data.chapter_id is not None and data.chapter_id != source.id:
        found = db.get(CurriculumChapter, data.chapter_id)
        if found is None:
            raise CurriculumNotFoundError("章")
        if found.course != source.course:
            raise CurriculumConflictError("別のコースの章には移せません")
        target = found
    remaining = [x for x in source.lessons if x.id != lesson.id]
    if target is source:
        remaining.insert(min(data.position, len(remaining)), lesson)
        _renumber(source, remaining)
    else:
        _renumber(source, remaining)
        lessons = list(target.lessons)
        lessons.insert(min(data.position, len(lessons)), lesson)
        lesson.chapter = target
        _renumber(target, lessons)
    db.commit()
    db.refresh(lesson)
    return _read(db, lesson)


def delete_lesson(db: Session, lesson_id: int) -> None:
    lesson = _lesson(db, lesson_id)
    chapter = lesson.chapter
    _renumber(chapter, [x for x in chapter.lessons if x.id != lesson_id])
    db.delete(lesson)
    db.commit()


def add_note(db: Session, lesson_id: int, note: LessonNote) -> LessonRead:
    lesson = _lesson(db, lesson_id)
    entry = f"### Q. {note.question.strip()}\n\n{note.answer.strip()}"
    lesson.notes = f"{lesson.notes.rstrip()}\n\n{entry}".strip()
    db.commit()
    return _read(db, lesson)


def set_read(db: Session, lesson_id: int, read: bool, today: date) -> LessonRead:
    lesson = _lesson(db, lesson_id)
    lesson.read_on = today if read else None
    db.commit()
    return _read(db, lesson)


def lesson_refs(db: Session, ids: set[int]) -> dict[int, LessonRef]:
    """Links for the lessons that exist among these ids (corrections point to them)."""
    lessons = list(db.scalars(select(Lesson).where(Lesson.id.in_(ids)))) if ids else []
    refs: dict[int, LessonRef] = {}
    for course in {x.chapter.course for x in lessons}:
        _, places = _numbering(_chapters(db, course))  # type: ignore[arg-type]
        for lesson in lessons:
            if lesson.chapter.course == course:
                place = places[lesson.id]
                refs[lesson.id] = LessonRef(
                    id=lesson.id, label=f"{place.chapter_label} {place.number}", title=lesson.title
                )
    return refs
