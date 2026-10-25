from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.entries import DbSession
from app.schemas.vocab import (
    CefrFilter,
    VocabDetail,
    VocabKind,
    VocabList,
    VocabOverview,
    VocabUpdate,
)
from app.services import vocab_service

router = APIRouter(prefix="/api/vocab", tags=["vocab"])


@router.get("", response_model=VocabList)
def list_vocab(
    db: DbSession,
    kind: VocabKind | None = None,
    cefr: CefrFilter | None = None,
    tag_id: int | None = None,
    query: Annotated[str | None, Query(max_length=200)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
) -> VocabList:
    return vocab_service.list_items(
        db, kind=kind, cefr=cefr, tag_id=tag_id, query=query, page=page, page_size=page_size
    )


@router.get("/overview", response_model=VocabOverview)
def vocab_overview(db: DbSession) -> VocabOverview:
    return vocab_service.overview(db)


@router.get("/{vocab_id}", response_model=VocabDetail)
def get_vocab(vocab_id: int, db: DbSession) -> VocabDetail:
    return vocab_service.detail(db, vocab_id)


@router.patch("/{vocab_id}", response_model=VocabDetail)
def update_vocab(vocab_id: int, data: VocabUpdate, db: DbSession) -> VocabDetail:
    return vocab_service.update_item(db, vocab_id, data)


@router.delete("/{vocab_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vocab(vocab_id: int, db: DbSession) -> None:
    vocab_service.delete_item(db, vocab_id)
