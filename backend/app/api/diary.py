from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.entries import DbSession
from app.core.clock import get_today
from app.schemas.diary import DiaryIn, DiaryRead, DiarySummary, DiaryUpdate
from app.services import diary_service

router = APIRouter(prefix="/api/diaries", tags=["diary"])

Today = Annotated[date, Depends(get_today)]


@router.get("", response_model=list[DiarySummary])
def list_diaries(db: DbSession) -> list[DiarySummary]:
    return [diary_service.summary(e) for e in diary_service.list_entries(db)]


@router.post("", response_model=DiaryRead, status_code=status.HTTP_201_CREATED)
def create_diary(data: DiaryIn, db: DbSession, today: Today) -> DiaryRead:
    """Keep a diary Claude corrected (used by the MCP server); its words join the word book."""
    return diary_service.read(diary_service.create(db, data, today))


@router.get("/{diary_id}", response_model=DiaryRead)
def get_diary(diary_id: int, db: DbSession) -> DiaryRead:
    return diary_service.read(diary_service.get(db, diary_id))


@router.patch("/{diary_id}", response_model=DiaryRead)
def update_diary(diary_id: int, data: DiaryUpdate, db: DbSession) -> DiaryRead:
    return diary_service.read(diary_service.update_entry(db, diary_id, data))


@router.delete("/{diary_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_diary(diary_id: int, db: DbSession) -> None:
    diary_service.delete(db, diary_id)
