from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.entry import _in
from app.models.vocab import CEFR_LEVELS, VOCAB_KINDS, VocabItem

CHAT_ROLES = ("user", "assistant")
CANDIDATE_STATUSES = ("pending", "registered", "dismissed")


class Conversation(Base):
    """One chat with the AI, like a conversation in the Claude app."""

    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(default=1, server_default="1", index=True)
    title: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())

    messages: Mapped[list["ChatMessage"]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ChatMessage.id",
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (CheckConstraint(_in("role", CHAT_ROLES), name="ck_chat_messages_role"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String)
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    conversation: Mapped[Conversation] = relationship(back_populates="messages")
    candidates: Mapped[list["WordCandidate"]] = relationship(
        back_populates="message",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="WordCandidate.id",
    )


class WordCandidate(Base):
    """A word the chat AI proposed; it reaches the word book only when the user registers it."""

    __tablename__ = "word_candidates"
    __table_args__ = (
        CheckConstraint(_in("kind", VOCAB_KINDS), name="ck_word_candidates_kind"),
        CheckConstraint(_in("cefr", CEFR_LEVELS), name="ck_word_candidates_cefr"),
        CheckConstraint(_in("status", CANDIDATE_STATUSES), name="ck_word_candidates_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    message_id: Mapped[int] = mapped_column(
        ForeignKey("chat_messages.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String)
    headword: Mapped[str] = mapped_column(Text)
    part_of_speech: Mapped[str | None] = mapped_column(String)
    meaning_ja: Mapped[str] = mapped_column(Text)
    cefr: Mapped[str | None] = mapped_column(String)
    example_sentence: Mapped[str] = mapped_column(Text)
    example_translation: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String, default="pending", server_default="pending")
    vocab_item_id: Mapped[int | None] = mapped_column(
        ForeignKey("vocab_items.id", ondelete="SET NULL"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    message: Mapped[ChatMessage] = relationship(back_populates="candidates")
    vocab_item: Mapped[VocabItem | None] = relationship()
