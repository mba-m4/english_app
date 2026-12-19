"""The IELTS course: lessons and prompts Claude writes, essays written in the app."""

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.diary import DIARY_WORD_ROLES
from app.models.entry import _in
from app.models.vocab import VocabItem

# General Training, skill by skill and part by part.
IELTS_PARTS = (
    "writing_task1",
    "writing_task2",
    "reading_section1",
    "reading_section2",
    "reading_section3",
    "listening_part1",
    "listening_part2",
    "listening_part3",
    "listening_part4",
    "speaking_part1",
    "speaking_part2",
    "speaking_part3",
)
# The parts answered by writing an essay or a letter.
WRITING_PARTS = ("writing_task1", "writing_task2")


class IeltsLesson(Base):
    """A lesson on one part: what it asks, how it is scored and how to tackle it (Markdown)."""

    __tablename__ = "ielts_lessons"
    __table_args__ = (CheckConstraint(_in("part", IELTS_PARTS), name="ck_ielts_lessons_part"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(default=1, server_default="1", index=True)
    part: Mapped[str] = mapped_column(String, index=True)
    title: Mapped[str] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class IeltsPrompt(Base):
    """A writing task to practise with."""

    __tablename__ = "ielts_prompts"
    __table_args__ = (CheckConstraint(_in("part", WRITING_PARTS), name="ck_ielts_prompts_part"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(default=1, server_default="1", index=True)
    part: Mapped[str] = mapped_column(String, index=True)
    # Task 2: opinion, discussion, advantages, problem_solution, two_part; Task 1: the letter.
    essay_type: Mapped[str] = mapped_column(String, default="", server_default="")
    prompt: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class IeltsEssay(Base):
    """An answer written in the app, then graded by Claude like the diary."""

    __tablename__ = "ielts_essays"
    __table_args__ = (CheckConstraint(_in("part", WRITING_PARTS), name="ck_ielts_essays_part"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(default=1, server_default="1", index=True)
    # Cleared when the prompt is deleted; its text stays below.
    prompt_id: Mapped[int | None] = mapped_column(
        ForeignKey("ielts_prompts.id", ondelete="SET NULL"), index=True
    )
    part: Mapped[str] = mapped_column(String, index=True)
    prompt: Mapped[str] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)
    seconds_spent: Mapped[int | None]
    submitted_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # The grading as JSON (bands, corrections, model answer...); NULL until graded.
    feedback: Mapped[str | None] = mapped_column(Text)
    graded_at: Mapped[datetime | None]

    words: Mapped[list["IeltsEssayWord"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="IeltsEssayWord.id"
    )


class IeltsEssayWord(Base):
    """A word of the essay or its model answer, kept in the word book."""

    __tablename__ = "ielts_essay_words"
    __table_args__ = (
        CheckConstraint(_in("role", DIARY_WORD_ROLES), name="ck_ielts_essay_words_role"),
        UniqueConstraint("essay_id", "vocab_item_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    essay_id: Mapped[int] = mapped_column(
        ForeignKey("ielts_essays.id", ondelete="CASCADE"), index=True
    )
    vocab_item_id: Mapped[int] = mapped_column(
        ForeignKey("vocab_items.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String)
    meaning_ja: Mapped[str] = mapped_column(Text)

    item: Mapped[VocabItem] = relationship()
