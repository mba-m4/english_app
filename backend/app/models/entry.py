from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKey,
    LargeBinary,
    String,
    Table,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

ENTRY_TYPES = ("word", "phrase")
FORMALITIES = ("casual", "neutral", "formal", "slang")
SOURCES = ("ai", "manual")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


entry_tags = Table(
    "entry_tags",
    Base.metadata,
    Column("entry_id", ForeignKey("entries.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)


class Entry(Base):
    __tablename__ = "entries"
    __table_args__ = (CheckConstraint(_in("type", ENTRY_TYPES), name="ck_entries_type"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(default=1, server_default="1", index=True)
    type: Mapped[str] = mapped_column(String)
    japanese_text: Mapped[str] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    expressions: Mapped[list["Expression"]] = relationship(
        back_populates="entry",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Expression.id",
    )
    embedding: Mapped["EntryEmbedding | None"] = relationship(
        back_populates="entry", cascade="all, delete-orphan", passive_deletes=True
    )
    tags: Mapped[list["Tag"]] = relationship(
        secondary=entry_tags, back_populates="entries", passive_deletes=True, order_by="Tag.name"
    )


# A scene of the learner's own life, or an IELTS topic (kept apart from the scenes).
TAG_KINDS = ("scene", "ielts")


class Tag(Base):
    __tablename__ = "tags"
    __table_args__ = (CheckConstraint(_in("kind", TAG_KINDS), name="ck_tags_kind"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Text, unique=True)
    color: Mapped[str] = mapped_column(String, default="#2F6E58", server_default="#2F6E58")
    kind: Mapped[str] = mapped_column(String, default="scene", server_default="scene")

    entries: Mapped[list[Entry]] = relationship(
        secondary=entry_tags, back_populates="tags", passive_deletes=True
    )


class EntryEmbedding(Base):
    __tablename__ = "entry_embeddings"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    entry_id: Mapped[int] = mapped_column(ForeignKey("entries.id", ondelete="CASCADE"), unique=True)
    vector: Mapped[bytes] = mapped_column(LargeBinary)
    model: Mapped[str] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    entry: Mapped[Entry] = relationship(back_populates="embedding")


class Expression(Base):
    __tablename__ = "expressions"
    __table_args__ = (
        CheckConstraint(_in("formality", FORMALITIES), name="ck_expressions_formality"),
        CheckConstraint(_in("source", SOURCES), name="ck_expressions_source"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    entry_id: Mapped[int] = mapped_column(ForeignKey("entries.id", ondelete="CASCADE"), index=True)
    english_text: Mapped[str] = mapped_column(Text)
    formality: Mapped[str] = mapped_column(String)
    nuance: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    entry: Mapped[Entry] = relationship(back_populates="expressions")
    example_sentences: Mapped[list["ExampleSentence"]] = relationship(
        back_populates="expression",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ExampleSentence.id",
    )


class ExampleSentence(Base):
    __tablename__ = "example_sentences"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    expression_id: Mapped[int] = mapped_column(
        ForeignKey("expressions.id", ondelete="CASCADE"), index=True
    )
    english_sentence: Mapped[str] = mapped_column(Text)
    japanese_translation: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    expression: Mapped[Expression] = relationship(back_populates="example_sentences")
