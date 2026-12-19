from fastapi import APIRouter, status

from app.api.entries import DbSession
from app.schemas.ielts import (
    EssayFeedbackIn,
    EssayIn,
    EssayRead,
    EssayStatus,
    EssaySummary,
    IeltsPart,
    LessonIn,
    LessonRead,
    LessonSummary,
    LessonUpdate,
    PromptIn,
    PromptRead,
    WritingPart,
)
from app.services import ielts_service

router = APIRouter(prefix="/api/ielts", tags=["ielts"])


@router.get("/lessons", response_model=list[LessonSummary])
def list_lessons(db: DbSession, part: IeltsPart | None = None) -> list[LessonSummary]:
    return ielts_service.list_lessons(db, part)


@router.post("/lessons", response_model=LessonRead, status_code=status.HTTP_201_CREATED)
def create_lesson(data: LessonIn, db: DbSession) -> LessonRead:
    """A lesson Claude wrote (through the MCP server)."""
    return ielts_service.create_lesson(db, data)


@router.get("/lessons/{lesson_id}", response_model=LessonRead)
def get_lesson(lesson_id: int, db: DbSession) -> LessonRead:
    return ielts_service.get_lesson(db, lesson_id)


@router.patch("/lessons/{lesson_id}", response_model=LessonRead)
def update_lesson(lesson_id: int, data: LessonUpdate, db: DbSession) -> LessonRead:
    return ielts_service.update_lesson(db, lesson_id, data)


@router.delete("/lessons/{lesson_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lesson(lesson_id: int, db: DbSession) -> None:
    ielts_service.delete_lesson(db, lesson_id)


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
def submit_essay(data: EssayIn, db: DbSession) -> EssayRead:
    return ielts_service.submit_essay(db, data)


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
