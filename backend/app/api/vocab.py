from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.ai import LlmFactoryDep
from app.api.entries import DbSession
from app.core.clock import AddedWithin, added_since, get_today
from app.schemas.ai import WordExplanation, WordExplanationResponse
from app.schemas.vocab import (
    BatchFill,
    CefrFilter,
    ContextUpdate,
    MeaningUpdate,
    PendingExplanations,
    VocabDetail,
    VocabKind,
    VocabList,
    VocabOverview,
    VocabUpdate,
    WordRegistration,
)
from app.services import settings_service, study_service, vocab_service

Today = Annotated[date, Depends(get_today)]

router = APIRouter(prefix="/api/vocab", tags=["vocab"])


@router.get("", response_model=VocabList)
def list_vocab(
    db: DbSession,
    today: Annotated[date, Depends(get_today)],
    kind: VocabKind | None = None,
    cefr: CefrFilter | None = None,
    tag_id: int | None = None,
    query: Annotated[str | None, Query(max_length=200)] = None,
    added: AddedWithin | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
) -> VocabList:
    return vocab_service.list_items(
        db,
        kind=kind,
        cefr=cefr,
        tag_id=tag_id,
        query=query,
        since=added_since(added, today),
        page=page,
        page_size=page_size,
    )


@router.get("/overview", response_model=VocabOverview)
def vocab_overview(db: DbSession) -> VocabOverview:
    return vocab_service.overview(db)


@router.post("", response_model=VocabDetail, status_code=status.HTTP_201_CREATED)
def register_vocab(data: WordRegistration, db: DbSession, today: Today) -> VocabDetail:
    """Add one word straight to the word book (used by the MCP server for Claude)."""
    item = vocab_service.register_word(db, data, source="mcp")
    return get_vocab(item.id, db, today)


@router.post("/pronunciations", response_model=BatchFill)
def fill_pronunciations(db: DbSession, llms: LlmFactoryDep) -> BatchFill:
    model = settings_service.get_settings(db).ai_model
    return vocab_service.fill_pronunciations(db, llms.for_model(model), model)


@router.post("/confusables", response_model=BatchFill)
def fill_confusables(db: DbSession, llms: LlmFactoryDep) -> BatchFill:
    model = settings_service.get_settings(db).ai_model
    return vocab_service.fill_confusables(db, llms.for_model(model), model)


@router.get("/explanations/pending", response_model=PendingExplanations)
def pending_explanations(
    db: DbSession, limit: Annotated[int, Query(ge=1, le=100)] = 20
) -> PendingExplanations:
    """Words with no explanation yet (Claude Desktop writes them through the MCP server)."""
    return vocab_service.pending_explanations(db, limit)


@router.put("/{vocab_id}/explanation", response_model=WordExplanationResponse)
def save_explanation(
    vocab_id: int, data: WordExplanation, db: DbSession
) -> WordExplanationResponse:
    return vocab_service.save_explanation(db, vocab_id, data)


@router.post("/{vocab_id}/explanation", response_model=WordExplanationResponse)
def explain(vocab_id: int, db: DbSession, llms: LlmFactoryDep) -> WordExplanationResponse:
    model = settings_service.get_settings(db).ai_model
    return vocab_service.explain(db, llms.for_model(model), model, vocab_id)


@router.get("/{vocab_id}", response_model=VocabDetail)
def get_vocab(vocab_id: int, db: DbSession, today: Today) -> VocabDetail:
    detail = vocab_service.detail(db, vocab_id)
    return detail.model_copy(update={"recall_state": study_service.recall_of(db, vocab_id, today)})


@router.patch("/{vocab_id}", response_model=VocabDetail)
def update_vocab(vocab_id: int, data: VocabUpdate, db: DbSession, today: Today) -> VocabDetail:
    detail = vocab_service.update_item(db, vocab_id, data)
    return detail.model_copy(update={"recall_state": study_service.recall_of(db, vocab_id, today)})


@router.patch("/{vocab_id}/meanings/{meaning_id}", response_model=VocabDetail)
def update_meaning(
    vocab_id: int, meaning_id: int, data: MeaningUpdate, db: DbSession, today: Today
) -> VocabDetail:
    vocab_service.update_meaning(db, vocab_id, meaning_id, data)
    return get_vocab(vocab_id, db, today)


@router.delete("/{vocab_id}/meanings/{meaning_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_meaning(vocab_id: int, meaning_id: int, db: DbSession) -> None:
    vocab_service.delete_meaning(db, vocab_id, meaning_id)


@router.patch("/{vocab_id}/contexts/{context_id}", response_model=VocabDetail)
def update_context(
    vocab_id: int, context_id: int, data: ContextUpdate, db: DbSession, today: Today
) -> VocabDetail:
    vocab_service.update_context(db, vocab_id, context_id, data)
    return get_vocab(vocab_id, db, today)


@router.delete("/{vocab_id}/contexts/{context_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_context(vocab_id: int, context_id: int, db: DbSession) -> None:
    vocab_service.delete_context(db, vocab_id, context_id)


@router.delete("/{vocab_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vocab(vocab_id: int, db: DbSession) -> None:
    vocab_service.delete_item(db, vocab_id)
