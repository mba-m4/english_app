from typing import Annotated

import anthropic
from fastapi import APIRouter, Depends

from app.core.config import settings
from app.schemas.ai import SuggestRequest, SuggestResponse
from app.services.ai_service import AiProviderError, suggest_expressions

router = APIRouter(prefix="/api/ai", tags=["ai"])


def get_anthropic_client() -> anthropic.Anthropic:
    if not settings.anthropic_api_key:
        raise AiProviderError("ANTHROPIC_API_KEY が設定されていません")
    return anthropic.Anthropic(api_key=settings.anthropic_api_key, timeout=30.0)


@router.post("/suggest", response_model=SuggestResponse)
def suggest(
    data: SuggestRequest,
    client: Annotated[anthropic.Anthropic, Depends(get_anthropic_client)],
) -> SuggestResponse:
    suggestion = suggest_expressions(client, data.japanese_text, model=settings.ai_model)
    # duplicate detection via local embeddings is added in a later step
    return SuggestResponse(**suggestion.model_dump(), duplicate_candidates=[])
