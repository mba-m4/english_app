import type { Formality } from './entry'

export interface SuggestedExpression {
  english_text: string
  formality: Formality
  nuance: string
  example_sentence: string
  example_translation: string
}

export interface DuplicateCandidate {
  entry_id: number
  japanese_text: string
  similarity: number
}

export interface SuggestResponse {
  expressions: SuggestedExpression[]
  duplicate_candidates: DuplicateCandidate[]
  model: string
  usage: { input_tokens: number; output_tokens: number }
}
