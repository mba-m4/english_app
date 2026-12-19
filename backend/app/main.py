from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    ai,
    chat,
    curriculum,
    diary,
    entries,
    examples,
    expressions,
    ielts,
    reviews,
    study,
    tags,
    today,
    vocab,
    wordbook,
)
from app.api import settings as settings_api
from app.core.config import settings
from app.core.errors import register_error_handlers

app = FastAPI(title="English App API")
register_error_handlers(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(entries.router)
app.include_router(expressions.router)
app.include_router(examples.router)
app.include_router(tags.router)
app.include_router(study.router)
app.include_router(settings_api.router)
app.include_router(wordbook.router)
app.include_router(ai.router)
app.include_router(vocab.router)
app.include_router(chat.router)
app.include_router(diary.router)
app.include_router(ielts.router)
app.include_router(curriculum.router)
app.include_router(today.router)
app.include_router(reviews.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
