from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.api.entries import DbSession, EmbedderDep
from app.core.config import settings
from app.models import Tag
from app.schemas.ai import SuggestRequest, SuggestResponse, WordLookupRequest, WordLookupResponse
from app.schemas.entry import SimilarEntryRead
from app.services import entry_service, settings_service, vocab_service
from app.services.ai_service import AiProviderError, describe_word, suggest_expressions
from app.services.llm.factory import ConfiguredLlmFactory, LlmFactory
from app.services.text_similarity import contains_japanese

router = APIRouter(prefix="/api/ai", tags=["ai"])


def get_llm_factory(db: DbSession) -> LlmFactory:
    return ConfiguredLlmFactory(
        settings, settings_service.app_keys(settings_service.get_settings(db))
    )


LlmFactoryDep = Annotated[LlmFactory, Depends(get_llm_factory)]


@router.post("/suggest", response_model=SuggestResponse)
def suggest(
    data: SuggestRequest,
    llms: LlmFactoryDep,
    db: DbSession,
    embedder: EmbedderDep,
) -> SuggestResponse:
    model = settings_service.get_settings(db).ai_model
    # Only the learner's scenes: IELTS topics are for the words Claude picks per topic.
    scenes = select(Tag).where(Tag.kind == "scene").order_by(Tag.id)
    tag_ids = {tag.name: tag.id for tag in db.scalars(scenes)}
    suggestion = suggest_expressions(
        llms.for_model(model),
        data.text,
        model=model,
        scene_tags=list(tag_ids),
        source_lang=data.source_lang,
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
    llms: LlmFactoryDep,
    db: DbSession,
) -> WordLookupResponse:
    model = settings_service.get_settings(db).ai_model
    word = describe_word(llms.for_model(model), data.text, model=model)
    known = vocab_service.find_item(db, word.kind, word.headword)
    return WordLookupResponse(**word.model_dump(), vocab_id=known.id if known else None)
