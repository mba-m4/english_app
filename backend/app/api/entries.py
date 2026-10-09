from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import Entry
from app.schemas.entry import EntryCreate, EntryDetail
from app.services import entry_service

router = APIRouter(prefix="/api/entries", tags=["entries"])

DbSession = Annotated[Session, Depends(get_db)]


@router.post("", response_model=EntryDetail, status_code=status.HTTP_201_CREATED)
def create_entry(data: EntryCreate, db: DbSession) -> Entry:
    return entry_service.create_entry(db, data)


@router.get("/{entry_id}", response_model=EntryDetail)
def get_entry(entry_id: int, db: DbSession) -> Entry:
    return entry_service.get_entry(db, entry_id)
