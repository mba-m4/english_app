from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.clock import get_today
from app.core.db import get_db
from app.schemas.study import SessionRequest, SessionResponse, StudyOverview
from app.services import study_service

router = APIRouter(prefix="/api/study", tags=["study"])

DbSession = Annotated[Session, Depends(get_db)]
Today = Annotated[date, Depends(get_today)]


@router.get("/overview", response_model=StudyOverview)
def get_overview(db: DbSession, today: Today) -> StudyOverview:
    return study_service.get_overview(db, today)


@router.post("/session", response_model=SessionResponse)
def create_session(data: SessionRequest, db: DbSession, today: Today) -> SessionResponse:
    return study_service.build_session(db, data, today)
