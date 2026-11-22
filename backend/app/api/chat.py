from fastapi import APIRouter, status

from app.api.ai import LlmFactoryDep
from app.api.entries import DbSession
from app.schemas.chat import (
    ChatMessageRead,
    ConversationRead,
    ConversationSummary,
    SendMessage,
    SentMessages,
    WordCandidateRead,
)
from app.services import chat_service, settings_service

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.get("/conversations", response_model=list[ConversationSummary])
def list_conversations(db: DbSession) -> list[ConversationSummary]:
    return [ConversationSummary.model_validate(c) for c in chat_service.list_conversations(db)]


@router.post("/conversations", response_model=ConversationRead, status_code=status.HTTP_201_CREATED)
def create_conversation(db: DbSession) -> ConversationRead:
    return ConversationRead.model_validate(chat_service.create_conversation(db))


@router.get("/conversations/{conversation_id}", response_model=ConversationRead)
def get_conversation(conversation_id: int, db: DbSession) -> ConversationRead:
    return ConversationRead.model_validate(chat_service.get_conversation(db, conversation_id))


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(conversation_id: int, db: DbSession) -> None:
    chat_service.delete_conversation(db, conversation_id)


@router.post("/conversations/{conversation_id}/messages", response_model=SentMessages)
def send_message(
    conversation_id: int, data: SendMessage, db: DbSession, llms: LlmFactoryDep
) -> SentMessages:
    model = settings_service.get_settings(db).ai_model
    messages = chat_service.send_message(
        db, llms.for_model(model), model, conversation_id, data.content
    )
    return SentMessages(messages=[ChatMessageRead.model_validate(m) for m in messages])


@router.post("/candidates/{candidate_id}/register", response_model=WordCandidateRead)
def register_candidate(candidate_id: int, db: DbSession) -> WordCandidateRead:
    return WordCandidateRead.model_validate(chat_service.register_candidate(db, candidate_id))


@router.post("/candidates/{candidate_id}/dismiss", response_model=WordCandidateRead)
def dismiss_candidate(candidate_id: int, db: DbSession) -> WordCandidateRead:
    return WordCandidateRead.model_validate(chat_service.dismiss_candidate(db, candidate_id))
