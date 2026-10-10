from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Tag
from app.schemas.tag import TagCreate


class TagAlreadyExistsError(AppError):
    def __init__(self, tag: Tag) -> None:
        super().__init__(
            status.HTTP_409_CONFLICT,
            "TAG_ALREADY_EXISTS",
            f"タグ「{tag.name}」はすでにあります",
            {"tag_id": tag.id},
        )


class TagNotFoundError(AppError):
    def __init__(self, tag_ids: list[int]) -> None:
        super().__init__(
            status.HTTP_404_NOT_FOUND,
            "TAG_NOT_FOUND",
            "指定されたタグが見つかりません",
            {"tag_ids": tag_ids},
        )


def resolve_tags(db: Session, tag_ids: list[int]) -> list[Tag]:
    unique_ids = list(dict.fromkeys(tag_ids))
    tags = list(db.scalars(select(Tag).where(Tag.id.in_(unique_ids))))
    found = {t.id for t in tags}
    missing = [i for i in unique_ids if i not in found]
    if missing:
        raise TagNotFoundError(missing)
    return tags


def list_tags(db: Session) -> list[Tag]:
    return list(db.scalars(select(Tag).order_by(Tag.name)))


def create_tag(db: Session, data: TagCreate) -> Tag:
    existing = db.scalar(select(Tag).where(Tag.name == data.name))
    if existing is not None:
        raise TagAlreadyExistsError(existing)
    tag = Tag(name=data.name)
    if data.color is not None:
        tag.color = data.color
    db.add(tag)
    db.commit()
    db.refresh(tag)
    return tag
