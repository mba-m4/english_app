from typing import Annotated

import anthropic
from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.api.entries import DbSession, EmbedderDep
from app.core.config import settings
from app.models import Tag
from app.schemas.ai import SuggestResponse
from app.schemas.entry import JapaneseTextRequest, SimilarEntryRead
from app.services import entry_service, settings_service
from app.services.ai_service import AiProviderError, suggest_expressions

router = APIRouter(prefix="/api/ai", tags=["ai"])


def get_anthropic_client() -> anthropic.Anthropic:
    if not settings.anthropic_api_key:
        raise AiProviderError("ANTHROPIC_API_KEY が設定されていません")
    return anthropic.Anthropic(api_key=settings.anthropic_api_key, timeout=30.0)


@router.post("/suggest", response_model=SuggestResponse)
def suggest(
    data: JapaneseTextRequest,
    client: Annotated[anthropic.Anthropic, Depends(get_anthropic_client)],
    db: DbSession,
    embedder: EmbedderDep,
) -> SuggestResponse:
    duplicates = entry_service.find_duplicates(db, embedder, data.japanese_text)
    model = settings_service.get_settings(db).ai_model
    tag_ids = {tag.name: tag.id for tag in db.scalars(select(Tag).order_by(Tag.id))}
    suggestion = suggest_expressions(
        client, data.japanese_text, model=model, scene_tags=list(tag_ids)
    )
    return SuggestResponse(
        **suggestion.model_dump(),
        duplicate_candidates=[SimilarEntryRead.model_validate(d) for d in duplicates],
        suggested_tag_ids=[tag_ids[name] for name in suggestion.scene_tags],
    )
