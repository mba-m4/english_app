import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from fastapi import status
from sqlalchemy.orm import Session

from app.core.config import settings as config
from app.core.errors import AppError
from app.models import AppSettings
from app.schemas.settings import ApiKeyStatus, Provider, SettingsRead, SettingsUpdate

SETTINGS_ID = 1


def get_settings(db: Session) -> AppSettings:
    row = db.get(AppSettings, SETTINGS_ID)
    if row is None:
        row = AppSettings(id=SETTINGS_ID)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


PROVIDER_LABELS: dict[Provider, str] = {
    "anthropic": "Anthropic（Claude）",
    "gemini": "Google（Gemini）",
}


def update_settings(db: Session, data: SettingsUpdate) -> AppSettings:
    row = get_settings(db)
    for field, value in data.model_dump(exclude_unset=True).items():
        if field.endswith("_api_key"):
            value = (value or "").strip() or None
        setattr(row, field, value)
    db.commit()
    db.refresh(row)
    return row


def app_keys(row: AppSettings) -> dict[str, str | None]:
    """The keys entered on the settings screen, for the AI factory."""
    return {"anthropic": row.anthropic_api_key, "gemini": row.gemini_api_key}


def api_key(row: AppSettings, provider: Provider) -> str | None:
    """The key the AI uses: the one entered in the app, else the one in .env."""
    entered = app_keys(row)[provider]
    return entered or getattr(config, f"{provider}_api_key") or None


def mask_key(key: str) -> str:
    """Show the provider's fixed prefix (sk-ant-, AIza…) of a long key and its last four."""
    prefix = key[:7] if len(key) >= 16 else ""
    return f"{prefix}••••••••{key[-4:]}"


def _status(row: AppSettings, provider: Provider) -> ApiKeyStatus:
    entered = app_keys(row)[provider]
    key = api_key(row, provider)
    return ApiKeyStatus(
        provider=provider,
        label=PROVIDER_LABELS[provider],
        source=("app" if entered else "env") if key else None,
        last4=key[-4:] if key else None,
        masked=mask_key(key) if key else None,
    )


def read_settings(row: AppSettings) -> SettingsRead:
    return SettingsRead(
        ai_model=row.ai_model,  # type: ignore[arg-type]
        daily_goal=row.daily_goal,
        time_limit_seconds=row.time_limit_seconds,
        session_size=row.session_size,
        auto_explanation=row.auto_explanation,  # type: ignore[arg-type]
        daily_minutes=row.daily_minutes,  # type: ignore[arg-type]
        api_keys=[_status(row, p) for p in PROVIDER_LABELS],
    )


class BackupUnsupportedError(AppError):
    def __init__(self) -> None:
        super().__init__(
            status.HTTP_501_NOT_IMPLEMENTED,
            "BACKUP_UNSUPPORTED",
            "バックアップはSQLiteのDBでのみ利用できます",
        )


def backup_database(db: Session) -> bytes:
    """Return a consistent copy of the SQLite DB (via the online backup API)."""
    raw = db.connection().connection.driver_connection
    if not isinstance(raw, sqlite3.Connection):
        raise BackupUnsupportedError()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "backup.db"
        with closing(sqlite3.connect(path)) as dest:
            raw.backup(dest)
        return path.read_bytes()
