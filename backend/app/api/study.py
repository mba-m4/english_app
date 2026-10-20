from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.clock import get_today
from app.core.db import get_db
from app.schemas.entry import EntryType
from app.schemas.study import (
    BoardResponse,
    ReviewRequest,
    ReviewResponse,
    SessionRequest,
    SessionResponse,
    StudyCalendar,
    StudyOverview,
    StudyStats,
)
from app.services import study_service

router = APIRouter(prefix="/api/study", tags=["study"])

DbSession = Annotated[Session, Depends(get_db)]
Today = Annotated[date, Depends(get_today)]


@router.get("/overview", response_model=StudyOverview)
def get_overview(db: DbSession, today: Today, tag_id: int | None = None) -> StudyOverview:
    return study_service.get_overview(db, today, tag_id)


@router.get("/stats", response_model=StudyStats)
def get_stats(db: DbSession, today: Today) -> StudyStats:
    return study_service.get_stats(db, today)


@router.post("/session", response_model=SessionResponse)
def create_session(data: SessionRequest, db: DbSession, today: Today) -> SessionResponse:
    return study_service.build_session(db, data, today)


@router.post("/{study_item_id}/review", response_model=ReviewResponse)
def review(study_item_id: int, data: ReviewRequest, db: DbSession, today: Today) -> ReviewResponse:
    return study_service.review(db, study_item_id, data, today)


@router.get("/board", response_model=BoardResponse)
def get_board(
    db: DbSession, today: Today, type: EntryType | None = None, tag_id: int | None = None
) -> BoardResponse:
    return study_service.get_board(db, today, type, tag_id)


@router.get("/calendar", response_model=StudyCalendar)
def get_calendar(db: DbSession, today: Today) -> StudyCalendar:
    return study_service.get_calendar(db, today)
