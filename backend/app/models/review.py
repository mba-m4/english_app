"""The weekly review Claude Desktop does with the learner, kept once a week."""

from datetime import date, datetime

from sqlalchemy import Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class WeeklyReview(Base):
    """What went wrong this week and what to work on next week."""

    __tablename__ = "weekly_reviews"
    __table_args__ = (UniqueConstraint("user_id", "week_end"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(default=1, server_default="1", index=True)
    # The Sunday that ends the week reviewed (weeks run Monday to Sunday).
    week_end: Mapped[date] = mapped_column(index=True)
    reviewed_on: Mapped[date]
    # The week's weak points and what was done about them (Markdown).
    summary: Mapped[str] = mapped_column(Text)
    # What to work on next week.
    focus: Mapped[str] = mapped_column(Text, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
