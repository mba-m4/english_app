from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import entries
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


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
