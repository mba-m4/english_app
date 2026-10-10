from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.core.config import settings


def get_today() -> date:
    """Local calendar date used for SRS due dates; a dependency so tests can pin it."""
    return datetime.now(ZoneInfo(settings.timezone)).date()
