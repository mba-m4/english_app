from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    database_url: str = "sqlite:///./dev.db"
    anthropic_api_key: str = ""
    gemini_api_key: str = ""
    ai_model: str = "claude-haiku-5-5"
    # Per request; the newer models think before answering, so allow more than a chat reply.
    ai_timeout_seconds: float = 60.0
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    embedding_cache_dir: str = ".cache/fastembed"
    # Calibrated on Japanese samples with the model above (spelling variants >= 0.92,
    # related phrases ~0.53-0.83, unrelated <= 0.47).
    duplicate_threshold: float = 0.90
    duplicate_min_char_overlap: float = 0.3
    similar_threshold: float = 0.55
    similar_kana_min_char_overlap: float = 0.2
    similar_kana_heavy_threshold: float = 0.9
    # "Today" for study scheduling, so due dates roll over at local midnight.
    timezone: str = "Asia/Tokyo"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]


settings = Settings()
