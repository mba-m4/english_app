from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import ExampleSentence, Expression
from app.schemas.entry import (
    ExampleSentenceCreate,
    ExampleSentenceRead,
    ExpressionRead,
    ExpressionUpdate,
)
from app.services import example_service, expression_service

router = APIRouter(prefix="/api/expressions", tags=["expressions"])

DbSession = Annotated[Session, Depends(get_db)]


@router.patch("/{expression_id}", response_model=ExpressionRead)
def update_expression(expression_id: int, data: ExpressionUpdate, db: DbSession) -> Expression:
    return expression_service.update_expression(db, expression_id, data)


@router.delete("/{expression_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expression(expression_id: int, db: DbSession) -> None:
    expression_service.delete_expression(db, expression_id)


@router.post(
    "/{expression_id}/examples",
    response_model=ExampleSentenceRead,
    status_code=status.HTTP_201_CREATED,
)
def add_example(expression_id: int, data: ExampleSentenceCreate, db: DbSession) -> ExampleSentence:
    return example_service.add_example(db, expression_id, data)
