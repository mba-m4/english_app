from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.common import NonEmptyStr
from app.schemas.vocab import Cefr, VocabKind

CandidateStatus = Literal["pending", "registered", "dismissed"]


class ProposedWord(BaseModel):
    """A word as the chat AI proposes it (the propose_words tool's input)."""

    kind: VocabKind
    headword: NonEmptyStr
    part_of_speech: str
    meaning_ja: NonEmptyStr
    cefr: Cefr | None = None
    example_sentence: str
    example_translation: str


class WordCandidateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: VocabKind
    headword: str
    part_of_speech: str | None
    meaning_ja: str
    cefr: Cefr | None
    example_sentence: str
    example_translation: str
    status: CandidateStatus
    vocab_id: int | None = Field(validation_alias="vocab_item_id")


class ChatMessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime
    candidates: list[WordCandidateRead]


class ConversationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    updated_at: datetime


class ConversationRead(ConversationSummary):
    messages: list[ChatMessageRead]


class SendMessage(BaseModel):
    content: Annotated[NonEmptyStr, StringConstraints(max_length=4000)]


class SentMessages(BaseModel):
    """The user's message and the AI's reply, as saved."""

    messages: list[ChatMessageRead]
