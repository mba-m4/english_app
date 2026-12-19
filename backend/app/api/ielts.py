from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.entries import DbSession
from app.core.clock import get_today
from app.schemas.ielts import (
    EssayFeedbackIn,
    EssayIn,
    EssayRead,
    EssayStatus,
    EssaySummary,
    PromptIn,
    PromptRead,
    TopicRead,
    TopicWord,
    TopicWordIn,
    WritingPart,
)
from app.services import ielts_service

router = APIRouter(prefix="/api/ielts", tags=["ielts"])

Today = Annotated[date, Depends(get_today)]


@router.get("/prompts", response_model=list[PromptRead])
def list_prompts(db: DbSession, part: WritingPart | None = None) -> list[PromptRead]:
    return ielts_service.list_prompts(db, part)


@router.post("/prompts", response_model=list[PromptRead], status_code=status.HTTP_201_CREATED)
def add_prompts(data: list[PromptIn], db: DbSession) -> list[PromptRead]:
    """Tasks Claude wrote to practise with."""
    return ielts_service.add_prompts(db, data)


@router.delete("/prompts/{prompt_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_prompt(prompt_id: int, db: DbSession) -> None:
    ielts_service.delete_prompt(db, prompt_id)


@router.get("/essays", response_model=list[EssaySummary])
def list_essays(db: DbSession, status: EssayStatus | None = None) -> list[EssaySummary]:
    return ielts_service.list_essays(db, status)


@router.post("/essays", response_model=EssayRead, status_code=status.HTTP_201_CREATED)
def submit_essay(data: EssayIn, db: DbSession, today: Today) -> EssayRead:
    return ielts_service.submit_essay(db, data, today)


@router.get("/essays/{essay_id}", response_model=EssayRead)
def get_essay(essay_id: int, db: DbSession) -> EssayRead:
    return ielts_service.get_essay(db, essay_id)


@router.put("/essays/{essay_id}/feedback", response_model=EssayRead)
def grade_essay(essay_id: int, data: EssayFeedbackIn, db: DbSession) -> EssayRead:
    """Claude's grading (through the MCP server); the words join the word book."""
    return ielts_service.grade_essay(db, essay_id, data)


@router.delete("/essays/{essay_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_essay(essay_id: int, db: DbSession) -> None:
    ielts_service.delete_essay(db, essay_id)


@router.get("/topics", response_model=list[TopicRead])
def list_topics(db: DbSession, today: Today) -> list[TopicRead]:
    """The IELTS vocabulary topics with their words (laid out on first look)."""
    return ielts_service.topics(db, today)


@router.post(
    "/topics/{topic_id}/words", response_model=list[TopicWord], status_code=status.HTTP_201_CREATED
)
def add_topic_words(topic_id: int, words: list[TopicWordIn], db: DbSession) -> list[TopicWord]:
    """Words Claude picked for the topic, with an IELTS-style example sentence each."""
    return ielts_service.add_topic_words(db, topic_id, words)
