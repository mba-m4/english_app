from datetime import date

from pydantic import BaseModel, ConfigDict

from app.schemas.common import NonEmptyStr


class ReviewIn(BaseModel):
    summary: NonEmptyStr
    focus: str = ""


class ReviewRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    week_end: date
    reviewed_on: date
    summary: str
    focus: str
