import type { Formality, SimilarEntry } from './entry'
import type { SuggestedVocab } from './vocab'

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
