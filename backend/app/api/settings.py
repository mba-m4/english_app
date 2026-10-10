from datetime import datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.schemas.settings import SettingsRead, SettingsUpdate
from app.services import settings_service

router = APIRouter(prefix="/api/settings", tags=["settings"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=SettingsRead)
def get_settings(db: DbSession) -> SettingsRead:
    row = settings_service.get_settings(db)
    return SettingsRead(ai_model=row.ai_model, daily_goal=row.daily_goal)  # type: ignore[arg-type]


@router.patch("", response_model=SettingsRead)
def update_settings(data: SettingsUpdate, db: DbSession) -> SettingsRead:
    row = settings_service.update_settings(db, data)
    return SettingsRead(ai_model=row.ai_model, daily_goal=row.daily_goal)  # type: ignore[arg-type]


@router.get("/backup", response_class=Response)
def download_backup(db: DbSession) -> Response:
    data = settings_service.backup_database(db)
    stamp = datetime.now(ZoneInfo(settings.timezone)).strftime("%Y%m%d-%H%M%S")
    return Response(
        content=data,
        media_type="application/vnd.sqlite3",
        headers={"Content-Disposition": f'attachment; filename="english_app-{stamp}.db"'},
    )
