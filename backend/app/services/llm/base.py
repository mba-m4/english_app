"""The port the AI features talk to: "answer this as JSON matching this schema".

Each provider (Anthropic, Gemini, the development mock) is an adapter that turns a
`StructuredRequest` into its own API call and returns the parsed JSON object. The
features in `ai_service` never see a provider SDK.
"""

from dataclasses import dataclass
from typing import Any, Literal, Protocol

from fastapi import status

from app.core.errors import AppError
from app.schemas.ai import AiUsage

# Room for the newer models' thinking as well as a long answer.
MAX_OUTPUT_TOKENS = 16000


class AiProviderError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(status.HTTP_502_BAD_GATEWAY, "AI_PROVIDER_ERROR", message)


REFUSED = "AIが回答を控えました。言い回しを変えて試してください"
TRUNCATED = "AIの回答が長すぎて途中で切れました。短い文で試してください"
NO_ANSWER = "AIから回答を取得できませんでした"
CALL_FAILED = "AIの呼び出しに失敗しました"


@dataclass(frozen=True)
class StructuredRequest:
    """One question whose answer must be a JSON object matching `schema`."""

    # A short identifier of the task (also the Anthropic tool name).
    name: str
    description: str
    system: str
    schema: dict[str, Any]
    text: str
    model: str


@dataclass(frozen=True)
class StructuredResult:
    data: dict[str, Any]
    usage: AiUsage


@dataclass(frozen=True)
class ChatTurn:
    role: Literal["user", "assistant"]
    text: str


@dataclass(frozen=True)
class ChatTool:
    """The one tool the chat AI may call; its input must match `schema`."""

    name: str
    description: str
    schema: dict[str, Any]


@dataclass(frozen=True)
class ChatRequest:
    """The next reply in a conversation, given everything said so far."""

    system: str
    history: list[ChatTurn]
    tool: ChatTool
    model: str


@dataclass(frozen=True)
class ChatReply:
    text: str
    # Every input the AI called the tool with, in order.
    tool_inputs: list[dict[str, Any]]
    usage: AiUsage


class LlmClient(Protocol):
    def generate(self, request: StructuredRequest) -> StructuredResult:
        """Answer `request`; raise AiProviderError when no usable JSON comes back."""
        ...

    def chat(self, request: ChatRequest) -> ChatReply:
        """Reply to the conversation; raise AiProviderError when no reply comes back."""
        ...
