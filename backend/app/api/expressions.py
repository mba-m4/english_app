from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.services import expression_service

router = APIRouter(prefix="/api/expressions", tags=["expressions"])

DbSession = Annotated[Session, Depends(get_db)]


@router.delete("/{expression_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expression(expression_id: int, db: DbSession) -> None:
    expression_service.delete_expression(db, expression_id)
