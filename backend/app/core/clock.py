from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

from app.core.config import settings


def get_today() -> date:
    """Local calendar date used for SRS due dates; a dependency so tests can pin it."""
    return datetime.now(ZoneInfo(settings.timezone)).date()


def local_midnight_utc(day: date) -> datetime:
    """Start of a local calendar day as a naive UTC datetime (how timestamps are stored)."""
    local = datetime.combine(day, time(), tzinfo=ZoneInfo(settings.timezone))
    return local.astimezone(UTC).replace(tzinfo=None)
