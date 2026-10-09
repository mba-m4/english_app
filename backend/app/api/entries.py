from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import Entry
from app.schemas.entry import EntryCreate, EntryDetail, EntryList, EntryUpdate
from app.services import entry_service

router = APIRouter(prefix="/api/entries", tags=["entries"])

DbSession = Annotated[Session, Depends(get_db)]


@router.post("", response_model=EntryDetail, status_code=status.HTTP_201_CREATED)
def create_entry(data: EntryCreate, db: DbSession) -> Entry:
    return entry_service.create_entry(db, data)


@router.get("", response_model=EntryList)
def list_entries(
    db: DbSession,
    query: Annotated[str | None, Query(max_length=200)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> EntryList:
    return entry_service.list_entries(db, query, page, page_size)


@router.get("/{entry_id}", response_model=EntryDetail)
def get_entry(entry_id: int, db: DbSession) -> Entry:
    return entry_service.get_entry(db, entry_id)


@router.patch("/{entry_id}", response_model=EntryDetail)
def update_entry(entry_id: int, data: EntryUpdate, db: DbSession) -> Entry:
    return entry_service.update_entry(db, entry_id, data)


@router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_entry(entry_id: int, db: DbSession) -> None:
    entry_service.delete_entry(db, entry_id)
