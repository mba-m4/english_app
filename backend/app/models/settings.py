from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import settings
from app.core.db import Base

DEFAULT_DAILY_GOAL = 20


class AppSettings(Base):
    """User-editable settings; a single row (id=1) created on first read."""

    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    ai_model: Mapped[str] = mapped_column(String, default=lambda: settings.ai_model)
    daily_goal: Mapped[int] = mapped_column(default=DEFAULT_DAILY_GOAL)
    # Seconds per quiz question; NULL means no limit.
    time_limit_seconds: Mapped[int | None]
