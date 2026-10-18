from fastapi import status
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import ExampleSentence
from app.schemas.entry import ExampleSentenceCreate, ExampleSentenceUpdate
from app.services.expression_service import get_expression


class ExampleNotFoundError(AppError):
    def __init__(self, example_id: int) -> None:
        super().__init__(
            status.HTTP_404_NOT_FOUND,
            "EXAMPLE_NOT_FOUND",
            "指定された例文が見つかりません",
            {"example_id": example_id},
        )


def get_example(db: Session, example_id: int) -> ExampleSentence:
    example = db.get(ExampleSentence, example_id)
    if example is None:
        raise ExampleNotFoundError(example_id)
    return example


def add_example(db: Session, expression_id: int, data: ExampleSentenceCreate) -> ExampleSentence:
    expression = get_expression(db, expression_id)
    example = ExampleSentence(**data.model_dump())
    expression.example_sentences.append(example)
    db.commit()
    db.refresh(example)
    return example


def update_example(db: Session, example_id: int, data: ExampleSentenceUpdate) -> ExampleSentence:
    example = get_example(db, example_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(example, field, value)
    db.commit()
    db.refresh(example)
    return example


def delete_example(db: Session, example_id: int) -> None:
    db.delete(get_example(db, example_id))
    db.commit()
