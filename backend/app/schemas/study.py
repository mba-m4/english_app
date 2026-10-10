from pydantic import BaseModel

from app.services.srs import MasteryStatus


class StudyOverview(BaseModel):
    total: int
    due_count: int
    status_counts: dict[MasteryStatus, int]
