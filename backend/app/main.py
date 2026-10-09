from fastapi import FastAPI

from app.api import entries

app = FastAPI(title="English App API")
app.include_router(entries.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
