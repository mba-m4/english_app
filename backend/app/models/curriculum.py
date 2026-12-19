"""Courses as a syllabus: chapters of lesson slots that Claude Desktop fills in one by one."""

from datetime import date, datetime

from sqlalchemy import CheckConstraint, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.entry import _in

COURSES = ("grammar", "ielts")
# choice: pick one / fill: type the blank / correct: fix the sentence / reorder: put the pieces
# in order / transform: rewrite as asked.
EXERCISE_KINDS = ("choice", "fill", "correct", "reorder", "transform")


class CurriculumChapter(Base):
    """A chapter of a course: a grammar topic, an IELTS part, or the learner's own remedials."""

    __tablename__ = "curriculum_chapters"
    __table_args__ = (
        CheckConstraint(_in("course", COURSES), name="ck_curriculum_chapters_course"),
        UniqueConstraint("course", "key"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(default=1, server_default="1", index=True)
    course: Mapped[str] = mapped_column(String, index=True)
    # The IELTS part, or "personal" for the remedial chapter; NULL for ordinary chapters.
    key: Mapped[str | None] = mapped_column(String)
    title: Mapped[str] = mapped_column(Text)
    position: Mapped[int]

    lessons: Mapped[list["Lesson"]] = relationship(
        back_populates="chapter",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Lesson.position",
    )


class Lesson(Base):
    """One lesson: a slot in the syllabus until Claude writes its body (Markdown)."""

    __tablename__ = "lessons"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    chapter_id: Mapped[int] = mapped_column(
        ForeignKey("curriculum_chapters.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(Text)
    cefr: Mapped[str | None] = mapped_column(String)
    # What the lesson should cover, for whoever writes it.
    goal: Mapped[str] = mapped_column(Text, default="", server_default="")
    # Matters most for IELTS from around B1.
    focus: Mapped[bool] = mapped_column(default=False, server_default="0")
    body: Mapped[str | None] = mapped_column(Text)
    # Questions asked while reading and their answers, appended (Markdown).
    notes: Mapped[str] = mapped_column(Text, default="", server_default="")
    position: Mapped[int]
    # The day it was marked read (the app's today).
    read_on: Mapped[date | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    chapter: Mapped[CurriculumChapter] = relationship(back_populates="lessons")
    exercises: Mapped[list["Exercise"]] = relationship(
        back_populates="lesson",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Exercise.position",
    )


class Exercise(Base):
    """A check question for a lesson, asked again later until it sticks."""

    __tablename__ = "exercises"
    __table_args__ = (CheckConstraint(_in("kind", EXERCISE_KINDS), name="ck_exercises_kind"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String)
    # The question: a sentence with ___, the sentence to fix, or what to rewrite.
    prompt: Mapped[str] = mapped_column(Text)
    # JSON lists: the options (choice), the pieces in order (reorder); the accepted answers.
    choices: Mapped[str] = mapped_column(Text, default="[]", server_default="[]")
    answers: Mapped[str] = mapped_column(Text)
    explanation: Mapped[str] = mapped_column(Text, default="", server_default="")
    # Where it came from when it is not from the lesson itself, e.g. "12/18 の日記より".
    origin: Mapped[str] = mapped_column(Text, default="", server_default="")
    position: Mapped[int]
    # Spaced review: NULL until first answered; a miss comes back the next day.
    due_on: Mapped[date | None] = mapped_column(index=True)
    interval_days: Mapped[int] = mapped_column(default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    lesson: Mapped[Lesson] = relationship(back_populates="exercises")
    attempts: Mapped[list["ExerciseAttempt"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="ExerciseAttempt.id"
    )


class ExerciseAttempt(Base):
    """One answer, kept to count weak points by lesson."""

    __tablename__ = "exercise_attempts"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    exercise_id: Mapped[int] = mapped_column(
        ForeignKey("exercises.id", ondelete="CASCADE"), index=True
    )
    answer: Mapped[str] = mapped_column(Text)
    correct: Mapped[bool]
    answered_on: Mapped[date] = mapped_column(index=True)
    answered_at: Mapped[datetime] = mapped_column(server_default=func.now())
