from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.entries import DbSession
from app.core.clock import get_today
from app.schemas.review import ReviewIn, ReviewRead
from app.services import review_service

router = APIRouter(prefix="/api/reviews", tags=["reviews"])

Today = Annotated[date, Depends(get_today)]


@router.post("", response_model=ReviewRead, status_code=status.HTTP_201_CREATED)
def save_review(data: ReviewIn, db: DbSession, today: Today) -> ReviewRead:
    """The weekly review Claude Desktop did (through the MCP server)."""
    return ReviewRead.model_validate(review_service.save(db, data, today))


@router.get("", response_model=list[ReviewRead])
def list_reviews(db: DbSession, limit: Annotated[int, Query(ge=1, le=52)] = 8) -> list[ReviewRead]:
    return review_service.recent(db, limit)
