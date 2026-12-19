from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKey,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.entry import Expression, Tag, _in

VOCAB_KINDS = ("word", "idiom")
# Where a sentence for a word came from: the in-app chat, Claude through MCP, or a diary.
CONTEXT_SOURCES = ("chat", "mcp", "diary", "essay")
CEFR_LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")


vocab_tags = Table(
    "vocab_tags",
    Base.metadata,
    Column("vocab_item_id", ForeignKey("vocab_items.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)


class VocabItem(Base):
    """A word or idiom in the word book, extracted from translated phrases."""

    __tablename__ = "vocab_items"
    __table_args__ = (
        CheckConstraint(_in("kind", VOCAB_KINDS), name="ck_vocab_items_kind"),
        CheckConstraint(_in("cefr", CEFR_LEVELS), name="ck_vocab_items_cefr"),
        UniqueConstraint("user_id", "kind", "headword", name="uq_vocab_items_headword"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(default=1, server_default="1", index=True)
    kind: Mapped[str] = mapped_column(String)
    headword: Mapped[str] = mapped_column(Text)
    # NULL until judged (no AI info for the word yet).
    cefr: Mapped[str | None] = mapped_column(String)
    # American IPA without slashes; NULL until asked, "" when the AI gave none.
    ipa: Mapped[str | None] = mapped_column(Text)
    # Look-alike words for wrong choices, as a JSON list of {word, meaning_ja};
    # NULL until asked.
    confusables: Mapped[str | None] = mapped_column(Text)
    # The AI's WordExplanation as JSON; NULL until first asked for.
    explanation: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    meanings: Mapped[list["VocabMeaning"]] = relationship(
        back_populates="item",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="VocabMeaning.id",
    )
    occurrences: Mapped[list["VocabOccurrence"]] = relationship(
        back_populates="item", cascade="all, delete-orphan", passive_deletes=True
    )
    tags: Mapped[list[Tag]] = relationship(
        secondary=vocab_tags, passive_deletes=True, order_by="Tag.name"
    )
    contexts: Mapped[list["VocabContext"]] = relationship(
        back_populates="item",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="VocabContext.id",
    )


class VocabMeaning(Base):
    __tablename__ = "vocab_meanings"
    __table_args__ = (
        UniqueConstraint("vocab_item_id", "meaning_ja", name="uq_vocab_meanings_meaning"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    vocab_item_id: Mapped[int] = mapped_column(
        ForeignKey("vocab_items.id", ondelete="CASCADE"), index=True
    )
    meaning_ja: Mapped[str] = mapped_column(Text)
    part_of_speech: Mapped[str | None] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    item: Mapped[VocabItem] = relationship(back_populates="meanings")


class VocabOccurrence(Base):
    """A phrase (expression) the item appeared in, with the meaning it had there."""

    __tablename__ = "vocab_occurrences"

    vocab_item_id: Mapped[int] = mapped_column(
        ForeignKey("vocab_items.id", ondelete="CASCADE"), primary_key=True
    )
    expression_id: Mapped[int] = mapped_column(
        ForeignKey("expressions.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    meaning_id: Mapped[int | None] = mapped_column(
        ForeignKey("vocab_meanings.id", ondelete="SET NULL")
    )

    item: Mapped[VocabItem] = relationship(back_populates="occurrences")
    expression: Mapped[Expression] = relationship()
    meaning: Mapped[VocabMeaning | None] = relationship()


class VocabContext(Base):
    """A sentence the word was met in outside the translator, kept as its example."""

    __tablename__ = "vocab_contexts"
    __table_args__ = (
        CheckConstraint(_in("source", CONTEXT_SOURCES), name="ck_vocab_contexts_source"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    vocab_item_id: Mapped[int] = mapped_column(
        ForeignKey("vocab_items.id", ondelete="CASCADE"), index=True
    )
    english_sentence: Mapped[str] = mapped_column(Text)
    japanese_translation: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String)
    # The in-app chat it came from; cleared when that conversation is deleted.
    conversation_id: Mapped[int | None] = mapped_column(index=True)
    # The diary it was written in; cleared when that diary is deleted.
    diary_id: Mapped[int | None] = mapped_column(
        ForeignKey("diary_entries.id", ondelete="SET NULL"), index=True
    )
    # The IELTS essay it was written in; cleared when that essay is deleted.
    essay_id: Mapped[int | None] = mapped_column(
        ForeignKey("ielts_essays.id", ondelete="SET NULL"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    item: Mapped[VocabItem] = relationship(back_populates="contexts")
