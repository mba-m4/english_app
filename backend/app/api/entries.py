from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.clock import get_today
from app.core.db import get_db
from app.models import Entry
from app.schemas.entry import (
    AddedWithin,
    DuplicatesResponse,
    EntryCreate,
    EntryDetail,
    EntryList,
    EntrySort,
    EntryType,
    EntryUpdate,
    ExpressionsAdd,
    JapaneseTextRequest,
    SimilarEntryRead,
)
from app.services import entry_service
from app.services.embedding_service import Embedder, get_embedder

router = APIRouter(prefix="/api/entries", tags=["entries"])

DbSession = Annotated[Session, Depends(get_db)]
EmbedderDep = Annotated[Embedder, Depends(get_embedder)]
Today = Annotated[date, Depends(get_today)]


@router.post("", response_model=EntryDetail, status_code=status.HTTP_201_CREATED)
def create_entry(data: EntryCreate, db: DbSession, embedder: EmbedderDep) -> Entry:
    return entry_service.create_entry(db, data, embedder)


@router.get("", response_model=EntryList)
def list_entries(
    db: DbSession,
    today: Today,
    query: Annotated[str | None, Query(max_length=200)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    tag_id: int | None = None,
    sort: EntrySort = "newest",
    added: AddedWithin | None = None,
    type: EntryType | None = None,
) -> EntryList:
    return entry_service.list_entries(
        db, query, page, page_size, tag_id, today=today, sort=sort, added=added, entry_type=type
    )


@router.post("/duplicates", response_model=DuplicatesResponse)
def find_duplicates(
    data: JapaneseTextRequest, db: DbSession, embedder: EmbedderDep
) -> DuplicatesResponse:
    candidates = entry_service.find_duplicates(db, embedder, data.japanese_text)
    return DuplicatesResponse(
        duplicate_candidates=[SimilarEntryRead.model_validate(c) for c in candidates]
    )


@router.get("/{entry_id}", response_model=EntryDetail)
def get_entry(entry_id: int, db: DbSession, embedder: EmbedderDep) -> EntryDetail:
    entry = entry_service.get_entry(db, entry_id)
    similar = entry_service.find_related(db, embedder, entry)
    return EntryDetail.model_validate(entry).model_copy(
        update={"similar_entries": [SimilarEntryRead.model_validate(s) for s in similar]}
    )


@router.patch("/{entry_id}", response_model=EntryDetail)
def update_entry(entry_id: int, data: EntryUpdate, db: DbSession, embedder: EmbedderDep) -> Entry:
    return entry_service.update_entry(db, entry_id, data, embedder)


@router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_entry(entry_id: int, db: DbSession) -> None:
    entry_service.delete_entry(db, entry_id)


@router.post(
    "/{entry_id}/expressions", response_model=EntryDetail, status_code=status.HTTP_201_CREATED
)
def add_expressions(entry_id: int, data: ExpressionsAdd, db: DbSession) -> Entry:
    return entry_service.add_expressions(db, entry_id, data.expressions)
