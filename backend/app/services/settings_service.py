from sqlalchemy.orm import Session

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
