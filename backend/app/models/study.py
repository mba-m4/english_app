from datetime import date, datetime

from sqlalchemy import CheckConstraint, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.entry import Expression, _in

RESULTS = ("correct", "incorrect", "skip")
QUIZ_TYPES = ("ja_to_en", "en_to_ja", "ja_to_en_input", "flashcard", "cloze", "speaking")


class StudyItem(Base):
    """SRS state for one expression (design §07, §11)."""

    __tablename__ = "study_items"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    expression_id: Mapped[int] = mapped_column(
        ForeignKey("expressions.id", ondelete="CASCADE"), unique=True
    )
    interval_days: Mapped[int] = mapped_column(default=0, server_default="0")
    ease_factor: Mapped[float] = mapped_column(default=2.5, server_default="2.5")
    repetitions: Mapped[int] = mapped_column(default=0, server_default="0")
    due_date: Mapped[date] = mapped_column(server_default=func.current_date(), index=True)
    last_reviewed_at: Mapped[datetime | None]

    expression: Mapped[Expression] = relationship()
    logs: Mapped[list["StudyLog"]] = relationship(
        back_populates="study_item",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="StudyLog.id",
    )


class StudyLog(Base):
    __tablename__ = "study_logs"
    __table_args__ = (
        CheckConstraint(_in("result", RESULTS), name="ck_study_logs_result"),
        CheckConstraint(_in("quiz_type", QUIZ_TYPES), name="ck_study_logs_quiz_type"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    study_item_id: Mapped[int] = mapped_column(
        ForeignKey("study_items.id", ondelete="CASCADE"), index=True
    )
    result: Mapped[str] = mapped_column(String)
    quiz_type: Mapped[str] = mapped_column(String)
    response_time_ms: Mapped[int | None]
    answered_at: Mapped[datetime] = mapped_column(server_default=func.now())

    study_item: Mapped[StudyItem] = relationship(back_populates="logs")
