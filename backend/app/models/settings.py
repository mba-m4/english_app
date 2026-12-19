from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import settings
from app.core.db import Base

DEFAULT_DAILY_GOAL = 20
DEFAULT_SESSION_SIZE = 20
# When the quiz shows the AI's explanation without being asked.
AUTO_EXPLANATIONS = ("always", "missed", "never")
DEFAULT_AUTO_EXPLANATION = "missed"
# Minutes a day for today's menu.
DEFAULT_DAILY_MINUTES = 30


class AppSettings(Base):
    """User-editable settings; a single row (id=1) created on first read."""

    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    ai_model: Mapped[str] = mapped_column(String, default=lambda: settings.ai_model)
    daily_goal: Mapped[int] = mapped_column(default=DEFAULT_DAILY_GOAL)
    # Seconds per quiz question; NULL means no limit.
    time_limit_seconds: Mapped[int | None]
    # Questions in one study session.
    session_size: Mapped[int] = mapped_column(
        default=DEFAULT_SESSION_SIZE, server_default=str(DEFAULT_SESSION_SIZE)
    )
    auto_explanation: Mapped[str] = mapped_column(
        String, default=DEFAULT_AUTO_EXPLANATION, server_default=DEFAULT_AUTO_EXPLANATION
    )
    daily_minutes: Mapped[int] = mapped_column(
        default=DEFAULT_DAILY_MINUTES, server_default=str(DEFAULT_DAILY_MINUTES)
    )
    # API keys entered on the settings screen; they win over the ones in .env.
    anthropic_api_key: Mapped[str | None] = mapped_column(Text)
    gemini_api_key: Mapped[str | None] = mapped_column(Text)
