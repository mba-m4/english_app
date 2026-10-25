import type { Formality, SimilarEntry } from './entry'
import type { Cefr, SuggestedVocab, VocabKind } from './vocab'

export type SourceLang = 'ja' | 'en'

export interface SuggestedExpression {
  english_text: string
  formality: Formality
  nuance: string
  example_sentence: string
  example_translation: string
  vocabulary: SuggestedVocab[]
}

export interface SuggestResponse {
  /** The input if it was Japanese, otherwise the AI's Japanese translation. */
  japanese_text: string
  expressions: SuggestedExpression[]
  duplicate_candidates: SimilarEntry[]
  model: string
  usage: { input_tokens: number; output_tokens: number }
  scene_tags: string[]
  /** Existing tags the AI picked as scenes for the phrase. */
  suggested_tag_ids: number[]
}

/** A dictionary-style description of one word, previewed before it is saved. */
export interface WordDescription {
  headword: string
  kind: VocabKind
  cefr: Cefr
  japanese_text: string
  meanings: { part_of_speech: string; meaning_ja: string }[]
  explanation: string
  examples: { english_sentence: string; japanese_translation: string }[]
  /** The words of the examples, registered with the word when it is saved. */
  vocabulary: SuggestedVocab[]
  model: string
  usage: { input_tokens: number; output_tokens: number }
  /** Set when the word is already in the word book. */
  vocab_id: number | null
}
