from typing import Literal

from pydantic import BaseModel

TodayKey = Literal["words", "grammar_review", "lesson", "ielts_vocab", "diary", "essay", "review"]


class TodayItem(BaseModel):
    key: TodayKey
    title: str
    detail: str
    # About how long it takes.
    minutes: int
    # Where to do it in the app; None when it is done with Claude Desktop.
    to: str | None
    done: bool
    # What to ask Claude Desktop, when that is the next step.
    hint: str | None = None


class TodayMenu(BaseModel):
    # The minutes a day set in the settings.
    minutes: int
    total_minutes: int
    items: list[TodayItem]
