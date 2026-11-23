from datetime import datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.schemas.settings import KeyCheck, Provider, SettingsRead, SettingsUpdate
from app.services import settings_service
from app.services.llm.key_check import KeyChecker, check_api_key

router = APIRouter(prefix="/api/settings", tags=["settings"])

DbSession = Annotated[Session, Depends(get_db)]


def get_key_checker() -> KeyChecker:
    return check_api_key


KeyCheckerDep = Annotated[KeyChecker, Depends(get_key_checker)]


@router.get("", response_model=SettingsRead)
def get_settings(db: DbSession) -> SettingsRead:
    return settings_service.read_settings(settings_service.get_settings(db))


@router.patch("", response_model=SettingsRead)
def update_settings(data: SettingsUpdate, db: DbSession) -> SettingsRead:
    return settings_service.read_settings(settings_service.update_settings(db, data))


@router.post("/api-keys/{provider}/check", response_model=KeyCheck)
def check_api_key_route(provider: Provider, db: DbSession, checker: KeyCheckerDep) -> KeyCheck:
    """Try the key the AI would use for this provider, without spending tokens."""
    key = settings_service.api_key(settings_service.get_settings(db), provider)
    if not key:
        return KeyCheck(ok=False, message="キーが設定されていません")
    error = checker(provider, key)
    return KeyCheck(ok=error is None, message=error or "接続できました")


@router.get("/backup", response_class=Response)
def download_backup(db: DbSession) -> Response:
    data = settings_service.backup_database(db)
    stamp = datetime.now(ZoneInfo(settings.timezone)).strftime("%Y%m%d-%H%M%S")
    return Response(
        content=data,
        media_type="application/vnd.sqlite3",
        headers={"Content-Disposition": f'attachment; filename="english_app-{stamp}.db"'},
    )
