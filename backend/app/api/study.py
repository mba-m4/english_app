from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.ai import LlmFactoryDep
from app.core.clock import AddedWithin, added_since, get_today
from app.core.db import get_db
from app.schemas.study import (
    BoardCard,
    BoardMove,
    BoardResponse,
    ExplainRequest,
    ExplanationResponse,
    ReviewRequest,
    ReviewResponse,
    SessionRequest,
    SessionResponse,
    StudyCalendar,
    StudyOverview,
    StudyProgress,
    StudyStats,
)
from app.schemas.vocab import CefrFilter, VocabKind
from app.services import settings_service, study_service

router = APIRouter(prefix="/api/study", tags=["study"])

DbSession = Annotated[Session, Depends(get_db)]
Today = Annotated[date, Depends(get_today)]


@router.get("/overview", response_model=StudyOverview)
def get_overview(
    db: DbSession,
    today: Today,
    kind: VocabKind | None = None,
    cefr: CefrFilter | None = None,
    tag_id: int | None = None,
    added: AddedWithin | None = None,
) -> StudyOverview:
    part = study_service.Slice(kind, cefr, tag_id, added_since(added, today))
    return study_service.get_overview(db, today, part)


@router.get("/stats", response_model=StudyStats)
def get_stats(db: DbSession, today: Today) -> StudyStats:
    return study_service.get_stats(db, today)


@router.post("/session", response_model=SessionResponse)
def create_session(data: SessionRequest, db: DbSession, today: Today) -> SessionResponse:
    return study_service.build_session(db, data, today)


@router.post("/{study_item_id}/review", response_model=ReviewResponse)
def review(study_item_id: int, data: ReviewRequest, db: DbSession, today: Today) -> ReviewResponse:
    return study_service.review(db, study_item_id, data, today)


@router.post("/{study_item_id}/explanation", response_model=ExplanationResponse)
def explain(
    study_item_id: int, data: ExplainRequest, db: DbSession, llms: LlmFactoryDep
) -> ExplanationResponse:
    model = settings_service.get_settings(db).ai_model
    return study_service.explain(db, llms.for_model(model), model, study_item_id, data)


@router.get("/board", response_model=BoardResponse)
def get_board(
    db: DbSession,
    today: Today,
    kind: VocabKind | None = None,
    cefr: CefrFilter | None = None,
    tag_id: int | None = None,
    added: AddedWithin | None = None,
) -> BoardResponse:
    part = study_service.Slice(kind, cefr, tag_id, added_since(added, today))
    return study_service.get_board(db, today, part)


@router.put("/board/{vocab_id}", response_model=BoardCard)
def move_board_card(vocab_id: int, data: BoardMove, db: DbSession, today: Today) -> BoardCard:
    return study_service.move_card(db, vocab_id, data.state, today)


@router.get("/progress", response_model=StudyProgress)
def get_progress(db: DbSession, today: Today) -> StudyProgress:
    return study_service.get_progress(db, today)


@router.get("/calendar", response_model=StudyCalendar)
def get_calendar(db: DbSession, today: Today) -> StudyCalendar:
    return study_service.get_calendar(db, today)
