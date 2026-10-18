from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import Tag
from app.schemas.tag import TagCreate, TagEntriesChange, TagRead, TagUpdate, TagWithCount
from app.services import tag_service

router = APIRouter(prefix="/api/tags", tags=["tags"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[TagWithCount])
def list_tags(db: DbSession) -> list[TagWithCount]:
    return tag_service.list_tags(db)


@router.post("", response_model=TagRead, status_code=status.HTTP_201_CREATED)
def create_tag(data: TagCreate, db: DbSession) -> Tag:
    return tag_service.create_tag(db, data)


@router.patch("/{tag_id}", response_model=TagRead)
def update_tag(tag_id: int, data: TagUpdate, db: DbSession) -> Tag:
    return tag_service.update_tag(db, tag_id, data)


@router.delete("/{tag_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tag(tag_id: int, db: DbSession) -> None:
    tag_service.delete_tag(db, tag_id)


@router.post("/{tag_id}/entries", response_model=TagWithCount)
def add_tag_to_entries(tag_id: int, data: TagEntriesChange, db: DbSession) -> TagWithCount:
    return tag_service.add_tag_to_entries(db, tag_id, data)


@router.post("/{tag_id}/entries/remove", response_model=TagWithCount)
def remove_tag_from_entries(tag_id: int, data: TagEntriesChange, db: DbSession) -> TagWithCount:
    return tag_service.remove_tag_from_entries(db, tag_id, data)
