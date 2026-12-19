from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, model_validator

from app.schemas.common import NonEmptyStr
from app.schemas.tag import TagRead
from app.services.srs import RecallState

VocabKind = Literal["word", "idiom"]
Cefr = Literal["A1", "A2", "B1", "B2", "C1", "C2"]


class SuggestedVocab(BaseModel):
    """A word or idiom the AI found in a suggested expression."""

    surface: NonEmptyStr  # as written in the expression
    headword: NonEmptyStr
    kind: VocabKind
    part_of_speech: str
    meaning_ja: NonEmptyStr  # meaning in this expression
    # Always set by the AI; an exported word may still be undetermined.
    cefr: Cefr | None = None


CefrFilter = Literal["A1", "A2", "B1", "B2", "C1", "C2", "none"]
ContextSource = Literal["chat", "mcp", "diary", "essay"]


class WordRegistration(BaseModel):
    """One word to add to the word book directly, with the sentence it was met in."""

    kind: VocabKind
    headword: NonEmptyStr
    meaning_ja: NonEmptyStr
    part_of_speech: str | None = None
    cefr: Cefr | None = None
    example_sentence: str | None = None
    example_translation: str | None = None


class VocabContextRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    english_sentence: str
    japanese_translation: str
    source: ContextSource
    conversation_id: int | None
    diary_id: int | None
    essay_id: int | None = None


class VocabSummary(BaseModel):
    id: int
    kind: VocabKind
    headword: str
    cefr: Cefr | None
    meanings: list[str]
    occurrence_count: int
    tags: list[TagRead]


class VocabList(BaseModel):
    items: list[VocabSummary]
    total: int
    page: int
    page_size: int


class VocabMeaningRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    meaning_ja: str
    part_of_speech: str | None


class VocabExample(BaseModel):
    english_sentence: str
    japanese_translation: str


class VocabOccurrenceRead(BaseModel):
    """A phrase the item came from, so its explanation can recall the lookup."""

    expression_id: int
    english_text: str
    entry_id: int
    japanese_text: str
    meaning_ja: str | None
    # The phrase's example sentences, so a single-word lookup still has context.
    examples: list[VocabExample] = []


class LookAlikeNote(BaseModel):
    word: str
    note: str


class RelatedExpression(BaseModel):
    expression: str
    note: str


class WordExplanation(BaseModel):
    """The AI's teacher-style explanation of one word, kept with the word."""

    # The one thing to take away: core image, how to remember it.
    point: NonEmptyStr
    # Part of speech, usage, collocations, its role in the example sentence.
    usage: str
    # How to tell the word from its look-alike wrong choices.
    look_alikes: list[LookAlikeNote]
    # Similar words, other ways to say it, opposites, with the difference.
    related: list[RelatedExpression]


class VocabDetail(BaseModel):
    id: int
    kind: VocabKind
    headword: str
    cefr: Cefr | None
    # Pronunciation in IPA, without slashes.
    ipa: str | None = None
    meanings: list[VocabMeaningRead]
    tags: list[TagRead]
    occurrences: list[VocabOccurrenceRead]
    # Sentences from a chat (in the app, or with Claude through MCP).
    contexts: list[VocabContextRead] = []
    # Same learning state as the board column the word sits in.
    recall_state: RecallState = "new"
    # The saved AI explanation, if one was made (in a quiz or by Claude Desktop).
    explanation: WordExplanation | None = None


class TagCount(TagRead):
    count: int


class VocabOverview(BaseModel):
    total: int
    kinds: dict[VocabKind, int]
    cefr: dict[CefrFilter, int]
    tags: list[TagCount]


class VocabUpdate(BaseModel):
    """Partial update: `cefr` may be null (undetermined); `tag_ids` replaces the set;
    `headword` and `kind` fix a mistaken registration."""

    cefr: Cefr | None = None
    tag_ids: list[int] | None = None
    headword: NonEmptyStr | None = None
    kind: VocabKind | None = None

    @model_validator(mode="after")
    def _reject_nulls(self) -> Self:
        for field in ("tag_ids", "headword", "kind"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class ContextUpdate(BaseModel):
    """Fix one example sentence: the English and/or its Japanese."""

    english_sentence: NonEmptyStr | None = None
    japanese_translation: str | None = None


class MeaningUpdate(BaseModel):
    """Fix one meaning: its Japanese and/or its part of speech."""

    meaning_ja: NonEmptyStr | None = None
    part_of_speech: str | None = None


class BatchFill(BaseModel):
    """One batch of words given something by the AI."""

    filled: int
    # Words still waiting after this batch.
    remaining: int


class PendingExplanation(BaseModel):
    """A word with no explanation yet, and what is known to write one."""

    id: int
    headword: str
    kind: VocabKind
    cefr: str | None
    # "part of speech: meaning" when the part of speech is known.
    meanings: list[str]
    # The sentence a quiz blanks the word in, if any.
    example: str | None
    # Look-alike words offered as wrong choices.
    look_alikes: list[str]


class PendingExplanations(BaseModel):
    words: list[PendingExplanation]
    # All words still waiting, including these.
    remaining: int
