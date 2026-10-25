import logging
from typing import Annotated, cast

import anthropic
from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.api.entries import DbSession, EmbedderDep
from app.core.config import settings
from app.models import Tag
from app.schemas.ai import SuggestRequest, SuggestResponse, WordLookupRequest, WordLookupResponse
from app.schemas.entry import SimilarEntryRead
from app.services import entry_service, settings_service, vocab_service
from app.services.ai_service import AiProviderError, describe_word, suggest_expressions
from app.services.mock_ai import MockAnthropic
from app.services.text_similarity import contains_japanese

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/ai", tags=["ai"])


def get_anthropic_client() -> anthropic.Anthropic:
    if not settings.anthropic_api_key:
        if settings.app_env == "development":
            logger.info("ANTHROPIC_API_KEY is not set: answering with the mock AI")
            return cast(anthropic.Anthropic, MockAnthropic())
        raise AiProviderError("ANTHROPIC_API_KEY が設定されていません")
    return anthropic.Anthropic(api_key=settings.anthropic_api_key, timeout=30.0)


@router.post("/suggest", response_model=SuggestResponse)
def suggest(
    data: SuggestRequest,
    client: Annotated[anthropic.Anthropic, Depends(get_anthropic_client)],
    db: DbSession,
    embedder: EmbedderDep,
) -> SuggestResponse:
    model = settings_service.get_settings(db).ai_model
    tag_ids = {tag.name: tag.id for tag in db.scalars(select(Tag).order_by(Tag.id))}
    suggestion = suggest_expressions(
        client, data.text, model=model, scene_tags=list(tag_ids), source_lang=data.source_lang
    )
    # Japanese input is kept as written; English input needs the AI's translation.
    is_japanese = data.source_lang == "ja" if data.source_lang else contains_japanese(data.text)
    japanese_text = data.text if is_japanese else suggestion.japanese_text
    if not japanese_text:
        raise AiProviderError("AIから日本語訳を取得できませんでした")
    duplicates = entry_service.find_duplicates(db, embedder, japanese_text)
    return SuggestResponse(
        **suggestion.model_dump(exclude={"japanese_text"}),
        japanese_text=japanese_text,
        duplicate_candidates=[SimilarEntryRead.model_validate(d) for d in duplicates],
        suggested_tag_ids=[tag_ids[name] for name in suggestion.scene_tags],
    )


@router.post("/word", response_model=WordLookupResponse)
def look_up_word(
    data: WordLookupRequest,
    client: Annotated[anthropic.Anthropic, Depends(get_anthropic_client)],
    db: DbSession,
) -> WordLookupResponse:
    model = settings_service.get_settings(db).ai_model
    word = describe_word(client, data.text, model=model)
    known = vocab_service.find_item(db, word.kind, word.headword)
    return WordLookupResponse(**word.model_dump(), vocab_id=known.id if known else None)
