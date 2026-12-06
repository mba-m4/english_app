from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.schemas.common import NonEmptyStr
from app.schemas.entry import Formality, SimilarEntryRead
from app.schemas.vocab import Cefr, SuggestedVocab, VocabKind


class SuggestedExpression(BaseModel):
    english_text: NonEmptyStr
    formality: Formality
    nuance: str
    example_sentence: str
    example_translation: str
    vocabulary: list[SuggestedVocab] = []


SourceLang = Literal["ja", "en"]


class SuggestRequest(BaseModel):
    """Japanese or English, like a translator's input box."""

    text: Annotated[NonEmptyStr, StringConstraints(max_length=500)]
    # Chosen by hand when the automatic guess (any kana/kanji = Japanese) is wrong.
    source_lang: SourceLang | None = None


class WordLookupRequest(BaseModel):
    text: Annotated[NonEmptyStr, StringConstraints(max_length=100)]


class AiUsage(BaseModel):
    input_tokens: int
    output_tokens: int


class AiSuggestion(BaseModel):
    expressions: list[SuggestedExpression] = Field(min_length=1)
    model: str
    usage: AiUsage
    # Names of existing tags the AI picked as scenes.
    scene_tags: list[str] = []
    # The AI's natural Japanese for the input (needed when the input is English).
    japanese_text: str | None = None


class SuggestResponse(AiSuggestion):
    japanese_text: str
    duplicate_candidates: list[SimilarEntryRead]
    suggested_tag_ids: list[int]


class WordMeaning(BaseModel):
    part_of_speech: str
    meaning_ja: NonEmptyStr


class WordExample(BaseModel):
    english_sentence: NonEmptyStr
    japanese_translation: NonEmptyStr


class WordDescription(BaseModel):
    """A dictionary-style description of one word, previewed before it is saved."""

    headword: NonEmptyStr
    kind: VocabKind
    cefr: Cefr
    japanese_text: NonEmptyStr
    meanings: list[WordMeaning] = Field(min_length=1)
    explanation: str
    examples: list[WordExample]
    # The words of the examples, registered with the word when it is saved.
    vocabulary: list[SuggestedVocab]
    model: str
    usage: AiUsage


class WordLookupResponse(WordDescription):
    # Set when the word is already in the word book.
    vocab_id: int | None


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


class WordExplanationResponse(WordExplanation):
    # True when the saved explanation was used and the AI was not asked.
    cached: bool
