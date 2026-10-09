import type { Formality, SimilarEntry } from './entry'

export interface SuggestedExpression {
  english_text: string
  formality: Formality
  nuance: string
  example_sentence: string
  example_translation: string
}

export interface SuggestResponse {
  expressions: SuggestedExpression[]
  duplicate_candidates: SimilarEntry[]
  model: string
  usage: { input_tokens: number; output_tokens: number }
}
