import type { SuggestedExpression } from '../types/ai'
import type { ExpressionCreate } from '../types/entry'

export function fromSuggestion(s: SuggestedExpression): ExpressionCreate {
  return {
    english_text: s.english_text,
    formality: s.formality,
    nuance: s.nuance,
    source: 'ai',
    example_sentences: [
      { english_sentence: s.example_sentence, japanese_translation: s.example_translation },
    ],
    vocabulary: s.vocabulary,
  }
}
