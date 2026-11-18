from datetime import UTC, date, datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from app.core.config import settings


def get_today() -> date:
    """Local calendar date used for SRS due dates; a dependency so tests can pin it."""
    return datetime.now(ZoneInfo(settings.timezone)).date()


def local_midnight_utc(day: date) -> datetime:
    """Start of a local calendar day as a naive UTC datetime (how timestamps are stored)."""
    local = datetime.combine(day, time(), tzinfo=ZoneInfo(settings.timezone))
    return local.astimezone(UTC).replace(tzinfo=None)


AddedWithin = Literal["today", "week"]
WEEK_DAYS = 7


def added_since(added: AddedWithin | None, today: date) -> datetime | None:
    """Earliest stored timestamp (naive UTC) for "registered today / in the last 7 days"."""
    if added is None:
        return None
    first_day = today if added == "today" else today - timedelta(days=WEEK_DAYS - 1)
    return local_midnight_utc(first_day)
