from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import ExampleSentence
from app.schemas.entry import ExampleSentenceRead, ExampleSentenceUpdate
from app.services import example_service

router = APIRouter(prefix="/api/examples", tags=["examples"])

DbSession = Annotated[Session, Depends(get_db)]


@router.patch("/{example_id}", response_model=ExampleSentenceRead)
def update_example(example_id: int, data: ExampleSentenceUpdate, db: DbSession) -> ExampleSentence:
    return example_service.update_example(db, example_id, data)


@router.delete("/{example_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_example(example_id: int, db: DbSession) -> None:
    example_service.delete_example(db, example_id)
