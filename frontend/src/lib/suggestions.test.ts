import { describe, expect, it } from 'vitest'
import type { SuggestedExpression } from '../types/ai'
import { fromSuggestion } from './suggestions'

const vocab = {
  surface: 'exhausted',
  headword: 'exhausted',
  kind: 'word' as const,
  part_of_speech: 'adjective',
  meaning_ja: '疲れ切った',
  cefr: 'B1' as const,
}

const suggestion: SuggestedExpression = {
  english_text: "I'm exhausted.",
  formality: 'neutral',
  nuance: '強い疲れ',
  example_sentence: "I'm exhausted after work.",
  example_translation: '仕事のあとでくたくた',
  vocabulary: [vocab],
}

describe('fromSuggestion', () => {
  it('turns a suggestion into an AI expression with its example', () => {
    expect(fromSuggestion(suggestion)).toMatchObject({
      english_text: "I'm exhausted.",
      source: 'ai',
      example_sentences: [
        {
          english_sentence: "I'm exhausted after work.",
          japanese_translation: '仕事のあとでくたくた',
        },
      ],
    })
  })

  it('passes the words through so the backend can register them', () => {
    expect(fromSuggestion(suggestion).vocabulary).toEqual([vocab])
  })
})
