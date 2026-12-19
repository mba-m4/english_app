from typing import Any

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Entry, Tag, entry_tags, vocab_tags
from app.schemas.tag import TagCreate, TagEntriesChange, TagUpdate, TagWithCount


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


class EntriesNotFoundError(AppError):
    def __init__(self, entry_ids: list[int]) -> None:
        super().__init__(
            status.HTTP_404_NOT_FOUND,
            "ENTRY_NOT_FOUND",
            "指定されたentryが見つかりません",
            {"entry_ids": entry_ids},
        )


def resolve_tags(db: Session, tag_ids: list[int]) -> list[Tag]:
    unique_ids = list(dict.fromkeys(tag_ids))
    tags = list(db.scalars(select(Tag).where(Tag.id.in_(unique_ids))))
    found = {t.id for t in tags}
    missing = [i for i in unique_ids if i not in found]
    if missing:
        raise TagNotFoundError(missing)
    return tags


def _tagged_count_of(link: Any, tag_column: Any) -> Any:
    return (
        select(func.count()).select_from(link).where(link.c.tag_id == tag_column).scalar_subquery()
    )


def _with_count(tag: Tag, entry_count: int, vocab_count: int) -> TagWithCount:
    return TagWithCount(
        id=tag.id,
        name=tag.name,
        color=tag.color,
        entry_count=entry_count,
        vocab_count=vocab_count,
    )


def list_tags(db: Session) -> list[TagWithCount]:
    entry_count = _tagged_count_of(entry_tags, Tag.id).correlate(Tag)
    vocab_count = _tagged_count_of(vocab_tags, Tag.id).correlate(Tag)
    rows = db.execute(
        select(Tag, entry_count, vocab_count).where(Tag.kind == "scene").order_by(Tag.name)
    ).all()
    return [_with_count(tag, entries, words) for tag, entries, words in rows]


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


def _resolve_entries(db: Session, entry_ids: list[int]) -> list[Entry]:
    unique_ids = list(dict.fromkeys(entry_ids))
    entries = list(db.scalars(select(Entry).where(Entry.id.in_(unique_ids))))
    found = {e.id for e in entries}
    missing = [i for i in unique_ids if i not in found]
    if missing:
        raise EntriesNotFoundError(missing)
    return entries


def _counted(db: Session, tag: Tag) -> TagWithCount:
    entry_count = db.scalar(select(_tagged_count_of(entry_tags, tag.id))) or 0
    vocab_count = db.scalar(select(_tagged_count_of(vocab_tags, tag.id))) or 0
    return _with_count(tag, entry_count, vocab_count)


def add_tag_to_entries(db: Session, tag_id: int, data: TagEntriesChange) -> TagWithCount:
    tag = get_tag(db, tag_id)
    for entry in _resolve_entries(db, data.entry_ids):
        if tag not in entry.tags:
            entry.tags.append(tag)
    db.commit()
    return _counted(db, tag)


def remove_tag_from_entries(db: Session, tag_id: int, data: TagEntriesChange) -> TagWithCount:
    tag = get_tag(db, tag_id)
    for entry in _resolve_entries(db, data.entry_ids):
        if tag in entry.tags:
            entry.tags.remove(tag)
    db.commit()
    return _counted(db, tag)
