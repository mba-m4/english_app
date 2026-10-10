from fastapi import status
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Expression
from app.schemas.entry import ExpressionUpdate


class ExpressionNotFoundError(AppError):
    def __init__(self, expression_id: int) -> None:
        super().__init__(
            status.HTTP_404_NOT_FOUND,
            "EXPRESSION_NOT_FOUND",
            "指定された表現が見つかりません",
            {"expression_id": expression_id},
        )


class LastExpressionError(AppError):
    def __init__(self, expression_id: int) -> None:
        super().__init__(
            status.HTTP_409_CONFLICT,
            "LAST_EXPRESSION",
            "最後の表現は削除できません。不要ならentryごと削除してください",
            {"expression_id": expression_id},
        )


def get_expression(db: Session, expression_id: int) -> Expression:
    expression = db.get(Expression, expression_id)
    if expression is None:
        raise ExpressionNotFoundError(expression_id)
    return expression


def update_expression(db: Session, expression_id: int, data: ExpressionUpdate) -> Expression:
    expression = get_expression(db, expression_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(expression, field, value)
    db.commit()
    db.refresh(expression)
    return expression


def delete_expression(db: Session, expression_id: int) -> None:
    # Every entry keeps at least one expression, the same rule POST /api/entries enforces.
    expression = get_expression(db, expression_id)
    if len(expression.entry.expressions) <= 1:
        raise LastExpressionError(expression_id)
    db.delete(expression)
    db.commit()
