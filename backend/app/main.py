from fastapi import FastAPI

app = FastAPI(title="English App API")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
