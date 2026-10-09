from fastapi import FastAPI

from app.api import entries
from app.core.errors import register_error_handlers

app = FastAPI(title="English App API")
register_error_handlers(app)
app.include_router(entries.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
