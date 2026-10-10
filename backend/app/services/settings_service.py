import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from fastapi import status
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import AppSettings
from app.schemas.settings import SettingsUpdate

SETTINGS_ID = 1


def get_settings(db: Session) -> AppSettings:
    row = db.get(AppSettings, SETTINGS_ID)
    if row is None:
        row = AppSettings(id=SETTINGS_ID)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def update_settings(db: Session, data: SettingsUpdate) -> AppSettings:
    row = get_settings(db)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    db.commit()
    db.refresh(row)
    return row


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
