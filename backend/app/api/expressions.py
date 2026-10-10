from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import Expression
from app.schemas.entry import ExpressionRead, ExpressionUpdate
from app.services import expression_service

router = APIRouter(prefix="/api/expressions", tags=["expressions"])

DbSession = Annotated[Session, Depends(get_db)]


@router.patch("/{expression_id}", response_model=ExpressionRead)
def update_expression(expression_id: int, data: ExpressionUpdate, db: DbSession) -> Expression:
    return expression_service.update_expression(db, expression_id, data)


@router.delete("/{expression_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expression(expression_id: int, db: DbSession) -> None:
    expression_service.delete_expression(db, expression_id)
