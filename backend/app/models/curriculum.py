"""Courses as a syllabus: chapters of lesson slots that Claude Desktop fills in one by one."""

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.entry import _in

COURSES = ("grammar", "ielts")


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
    read_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    chapter: Mapped[CurriculumChapter] = relationship(back_populates="lessons")
