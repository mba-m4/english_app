from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.entries import DbSession
from app.core.clock import get_today
from app.schemas.today import TodayMenu
from app.services import today_service

router = APIRouter(prefix="/api/today", tags=["today"])

Today = Annotated[date, Depends(get_today)]


@router.get("", response_model=TodayMenu)
def get_menu(db: DbSession, today: Today) -> TodayMenu:
    """What to do today, in order, sized by the minutes a day in the settings."""
    return today_service.menu(db, today)
