from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import Tag
from app.schemas.tag import TagCreate, TagRead
from app.services import tag_service

router = APIRouter(prefix="/api/tags", tags=["tags"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[TagRead])
def list_tags(db: DbSession) -> list[Tag]:
    return tag_service.list_tags(db)


@router.post("", response_model=TagRead, status_code=status.HTTP_201_CREATED)
def create_tag(data: TagCreate, db: DbSession) -> Tag:
    return tag_service.create_tag(db, data)
