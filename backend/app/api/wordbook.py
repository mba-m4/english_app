from datetime import datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.schemas.wordbook import ImportResult, Wordbook
from app.services import wordbook_service
from app.services.embedding_service import Embedder, get_embedder

router = APIRouter(prefix="/api/wordbook", tags=["wordbook"])

DbSession = Annotated[Session, Depends(get_db)]
EmbedderDep = Annotated[Embedder, Depends(get_embedder)]


@router.get("/export", response_model=Wordbook)
def export_wordbook(db: DbSession) -> JSONResponse:
    wordbook = wordbook_service.export_wordbook(db)
    stamp = datetime.now(ZoneInfo(settings.timezone)).strftime("%Y%m%d-%H%M%S")
    return JSONResponse(
        content=wordbook.model_dump(mode="json"),
        headers={
            "Content-Disposition": f'attachment; filename="english_app-wordbook-{stamp}.json"'
        },
    )


@router.post("/import", response_model=ImportResult)
def import_wordbook(data: Wordbook, db: DbSession, embedder: EmbedderDep) -> ImportResult:
    return wordbook_service.import_wordbook(db, embedder, data)
