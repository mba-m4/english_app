"""Chat with the AI, which may propose words for the word book as candidate cards."""

from datetime import UTC, datetime
from typing import Any

from fastapi import status
from pydantic import ValidationError
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import ChatMessage, Conversation, VocabContext, WordCandidate
from app.models.vocab import CEFR_LEVELS
from app.schemas.chat import ProposedWord
from app.schemas.vocab import WordRegistration
from app.services import vocab_service
from app.services.llm.base import ChatRequest, ChatTool, ChatTurn, LlmClient
from app.services.parts_of_speech import PARTS_OF_SPEECH, to_japanese

NEW_TITLE = "新しい会話"
TITLE_LENGTH = 30

SYSTEM_PROMPT = """あなたは日本人の英語学習者の会話相手で、英語の先生です。
ユーザーは日本語の口語（スラング・省略・代名詞が多い）や英語で話しかけてきます。
- 日本語で自然に会話しながら、ユーザーの言いたいことを英語でどう言うかを、
  ネイティブが日常で実際に使う自然な表現で示してください
- 意味のわからない言葉、誰・何を指すのかわからない代名詞、いくつにも解釈できる表現は、
  推測で訳したり省いたりせず、短く聞き返してください
- スマホで読むので返答は短めに。見出しや表などのマークダウンは使わないでください
- 単語の登録候補は propose_words ツールで出します。出すのは、ユーザーが「登録して」
  「まとめて」と頼んだとき、または意味を聞かれた単語だけです
  - headword は辞書の見出し語（原形。分詞形容詞は tired のようにそのまま）。
    固有名詞・略語は大文字を残し（Rhodes Scholar, ATAR）、それ以外は小文字にする。
    熟語・句動詞は kind を idiom にする
  - part_of_speech は一覧の日本語から、その語に実際にある品詞を選ぶ。meaning_ja はこの会話での意味
  - example_sentence は会話に出てきた英文をそのまま使い、なければ会話の内容に沿った
    自然な文にする。example_translation はその和訳
  - a, the, I, be のような基本語は頼まれない限り出さない
  - ツールを呼んだら、本文では候補を出したことを一言伝えるだけでよい（詳細はカードに出ます）"""

WORD_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "kind": {"type": "string", "enum": ["word", "idiom"]},
        "headword": {"type": "string", "description": "辞書の見出し語（原形）"},
        "part_of_speech": {
            "type": "string",
            "enum": list(PARTS_OF_SPEECH),
            "description": "その語に実際にある品詞",
        },
        "meaning_ja": {"type": "string", "description": "この会話での意味（日本語）"},
        "cefr": {"type": "string", "enum": list(CEFR_LEVELS)},
        "example_sentence": {"type": "string", "description": "会話に出てきた英文"},
        "example_translation": {"type": "string", "description": "その英文の和訳"},
    },
    "required": [
        "kind",
        "headword",
        "part_of_speech",
        "meaning_ja",
        "cefr",
        "example_sentence",
        "example_translation",
    ],
    "additionalProperties": False,
}

PROPOSE_WORDS = ChatTool(
    name="propose_words",
    description=(
        "英単語・熟語を単語帳の登録候補カードとしてユーザーに見せる。"
        "登録するかはユーザーがカードで選ぶ。"
    ),
    schema={
        "type": "object",
        "properties": {"words": {"type": "array", "items": WORD_SCHEMA}},
        "required": ["words"],
        "additionalProperties": False,
    },
)


class ConversationNotFoundError(AppError):
    def __init__(self) -> None:
        super().__init__(
            status.HTTP_404_NOT_FOUND, "CONVERSATION_NOT_FOUND", "指定された会話が見つかりません"
        )


class CandidateNotFoundError(AppError):
    def __init__(self) -> None:
        super().__init__(
            status.HTTP_404_NOT_FOUND, "CANDIDATE_NOT_FOUND", "指定された登録候補が見つかりません"
        )


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def list_conversations(db: Session) -> list[Conversation]:
    return list(
        db.scalars(
            select(Conversation).order_by(Conversation.updated_at.desc(), Conversation.id.desc())
        )
    )


def create_conversation(db: Session) -> Conversation:
    conversation = Conversation(title=NEW_TITLE)
    db.add(conversation)
    db.commit()
    return conversation


def get_conversation(db: Session, conversation_id: int) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if conversation is None:
        raise ConversationNotFoundError()
    return conversation


def delete_conversation(db: Session, conversation_id: int) -> None:
    conversation = get_conversation(db, conversation_id)
    # Registered words stay in the word book with their sentences, unlinked.
    db.execute(
        update(VocabContext)
        .where(VocabContext.conversation_id == conversation_id)
        .values(conversation_id=None)
    )
    db.delete(conversation)
    db.commit()


def _as_turn(message: ChatMessage) -> ChatTurn:
    text = message.content
    if message.candidates:
        words = ", ".join(c.headword for c in message.candidates)
        text = f"{text}\n\n（登録候補として出した単語: {words}）".strip()
    return ChatTurn("user" if message.role == "user" else "assistant", text)


def _candidates(tool_inputs: list[dict[str, Any]]) -> list[WordCandidate]:
    cards = []
    for tool_input in tool_inputs:
        for raw in tool_input.get("words", []):
            try:
                word = ProposedWord.model_validate(raw)
            except ValidationError:
                continue  # an unusable card is dropped, the reply still shows
            card = word.model_dump()
            card["part_of_speech"] = to_japanese(word.part_of_speech)
            cards.append(WordCandidate(**card))
    return cards


def send_message(
    db: Session, llm: LlmClient, model: str, conversation_id: int, text: str
) -> list[ChatMessage]:
    """Ask the AI with the whole conversation; save both messages only if it answers."""
    conversation = get_conversation(db, conversation_id)
    history = [*(_as_turn(m) for m in conversation.messages), ChatTurn("user", text)]
    reply = llm.chat(ChatRequest(SYSTEM_PROMPT, history, PROPOSE_WORDS, model))

    user = ChatMessage(role="user", content=text)
    assistant = ChatMessage(
        role="assistant",
        content=reply.text,
        candidates=_candidates(reply.tool_inputs),
    )
    conversation.messages += [user, assistant]
    if conversation.title == NEW_TITLE:
        conversation.title = " ".join(text.split())[:TITLE_LENGTH]
    conversation.updated_at = _now()
    db.commit()
    return [user, assistant]


def _candidate(db: Session, candidate_id: int) -> WordCandidate:
    candidate = db.get(WordCandidate, candidate_id)
    if candidate is None:
        raise CandidateNotFoundError()
    return candidate


def register_candidate(db: Session, candidate_id: int) -> WordCandidate:
    candidate = _candidate(db, candidate_id)
    if candidate.status == "registered" and candidate.vocab_item_id is not None:
        return candidate
    item = vocab_service.register_word(
        db,
        WordRegistration(
            kind=candidate.kind,  # type: ignore[arg-type]
            headword=candidate.headword,
            meaning_ja=candidate.meaning_ja,
            part_of_speech=candidate.part_of_speech,
            cefr=candidate.cefr,  # type: ignore[arg-type]
            example_sentence=candidate.example_sentence,
            example_translation=candidate.example_translation,
        ),
        source="chat",
        conversation_id=candidate.message.conversation_id,
    )
    candidate.status = "registered"
    candidate.vocab_item = item
    db.commit()
    return candidate


def dismiss_candidate(db: Session, candidate_id: int) -> WordCandidate:
    candidate = _candidate(db, candidate_id)
    if candidate.status == "pending":
        candidate.status = "dismissed"
        db.commit()
    return candidate
