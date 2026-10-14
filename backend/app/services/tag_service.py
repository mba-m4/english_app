from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Tag, entry_tags
from app.schemas.tag import TagCreate, TagUpdate, TagWithCount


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


def list_tags(db: Session) -> list[TagWithCount]:
    entry_count = (
        select(func.count())
        .select_from(entry_tags)
        .where(entry_tags.c.tag_id == Tag.id)
        .correlate(Tag)
        .scalar_subquery()
    )
    rows = db.execute(select(Tag, entry_count).order_by(Tag.name)).all()
    return [
        TagWithCount(id=tag.id, name=tag.name, color=tag.color, entry_count=count)
        for tag, count in rows
    ]


def get_tag(db: Session, tag_id: int) -> Tag:
    tag = db.get(Tag, tag_id)
    if tag is None:
        raise TagNotFoundError([tag_id])
    return tag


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


def update_tag(db: Session, tag_id: int, data: TagUpdate) -> Tag:
    tag = get_tag(db, tag_id)
    if data.name is not None:
        existing = db.scalar(select(Tag).where(Tag.name == data.name, Tag.id != tag_id))
        if existing is not None:
            raise TagAlreadyExistsError(existing)
        tag.name = data.name
    if data.color is not None:
        tag.color = data.color
    db.commit()
    db.refresh(tag)
    return tag


def delete_tag(db: Session, tag_id: int) -> None:
    # entry_tags rows go with it (ON DELETE CASCADE); the entries stay.
    db.delete(get_tag(db, tag_id))
    db.commit()
