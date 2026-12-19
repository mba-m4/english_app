from datetime import date, datetime

from sqlalchemy import CheckConstraint, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.curriculum import Lesson
from app.models.entry import _in
from app.models.vocab import VocabItem

# The four IELTS Writing criteria a diary is banded on.
IELTS_CRITERIA = (
    "task_response",
    "coherence_cohesion",
    "lexical_resource",
    "grammatical_range_accuracy",
)
CORRECTION_CATEGORIES = ("grammar", "vocabulary", "naturalness", "spelling", "punctuation")
# A word the learner used in the diary, or one suggested by the correction / model text.
DIARY_WORD_ROLES = ("used", "suggested")


class DiaryEntry(Base):
    """One day's diary, written and corrected with Claude (through the MCP server)."""

    __tablename__ = "diary_entries"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(default=1, server_default="1", index=True)
    written_on: Mapped[date] = mapped_column(index=True)
    original_text: Mapped[str] = mapped_column(Text)
    corrected_text: Mapped[str] = mapped_column(Text)
    # How the AI would write the same diary.
    model_text: Mapped[str] = mapped_column(Text)
    model_translation: Mapped[str] = mapped_column(Text, default="", server_default="")
    comment: Mapped[str] = mapped_column(Text, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    scores: Mapped[list["DiaryScore"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="DiaryScore.id"
    )
    corrections: Mapped[list["DiaryCorrection"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="DiaryCorrection.id"
    )
    model_notes: Mapped[list["DiaryModelNote"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="DiaryModelNote.id"
    )
    words: Mapped[list["DiaryWord"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="DiaryWord.id"
    )


class DiaryScore(Base):
    """The band (0-9) for one IELTS criterion, with why."""

    __tablename__ = "diary_scores"
    __table_args__ = (
        CheckConstraint(_in("criterion", IELTS_CRITERIA), name="ck_diary_scores_criterion"),
        CheckConstraint("band BETWEEN 0 AND 9", name="ck_diary_scores_band"),
        UniqueConstraint("diary_id", "criterion"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    diary_id: Mapped[int] = mapped_column(
        ForeignKey("diary_entries.id", ondelete="CASCADE"), index=True
    )
    criterion: Mapped[str] = mapped_column(String)
    band: Mapped[int]
    comment: Mapped[str] = mapped_column(Text, default="", server_default="")


class DiaryCorrection(Base):
    """One fix: the learner's words, the corrected words and why."""

    __tablename__ = "diary_corrections"
    __table_args__ = (
        CheckConstraint(
            _in("category", CORRECTION_CATEGORIES), name="ck_diary_corrections_category"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    diary_id: Mapped[int] = mapped_column(
        ForeignKey("diary_entries.id", ondelete="CASCADE"), index=True
    )
    original: Mapped[str] = mapped_column(Text)
    corrected: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String)
    explanation: Mapped[str] = mapped_column(Text)
    # The grammar lesson the fix belongs to, to count weak points by lesson.
    lesson_id: Mapped[int | None] = mapped_column(
        ForeignKey("lessons.id", ondelete="SET NULL"), index=True
    )

    lesson: Mapped["Lesson | None"] = relationship()


class DiaryModelNote(Base):
    """Why the AI's version reads better than the correction: a phrase of each and why."""

    __tablename__ = "diary_model_notes"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    diary_id: Mapped[int] = mapped_column(
        ForeignKey("diary_entries.id", ondelete="CASCADE"), index=True
    )
    # The phrase of the corrected diary; empty when the AI's version adds something new.
    corrected: Mapped[str] = mapped_column(Text, default="", server_default="")
    model: Mapped[str] = mapped_column(Text)
    explanation: Mapped[str] = mapped_column(Text)


class DiaryWord(Base):
    """A word of the diary, kept in the word book."""

    __tablename__ = "diary_words"
    __table_args__ = (
        CheckConstraint(_in("role", DIARY_WORD_ROLES), name="ck_diary_words_role"),
        UniqueConstraint("diary_id", "vocab_item_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    diary_id: Mapped[int] = mapped_column(
        ForeignKey("diary_entries.id", ondelete="CASCADE"), index=True
    )
    vocab_item_id: Mapped[int] = mapped_column(
        ForeignKey("vocab_items.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String)
    # The meaning it has in this diary.
    meaning_ja: Mapped[str] = mapped_column(Text)

    item: Mapped[VocabItem] = relationship()
