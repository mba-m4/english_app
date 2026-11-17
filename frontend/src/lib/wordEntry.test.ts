import { describe, expect, it } from 'vitest'
import type { WordDescription } from '../types/ai'
import { wordEntry } from './wordEntry'

const reservation: WordDescription = {
  headword: 'reservation',
  kind: 'word',
  cefr: 'B1',
  japanese_text: '予約',
  meanings: [
    { part_of_speech: 'noun', meaning_ja: '予約' },
    { part_of_speech: 'noun', meaning_ja: '懸念' },
  ],
  explanation: 'bookingとほぼ同じ',
  examples: [
    { english_sentence: 'I made a reservation for two.', japanese_translation: '2名で予約した' },
  ],
  vocabulary: [
    {
      surface: 'made',
      headword: 'make',
      kind: 'word',
      part_of_speech: 'verb',
      meaning_ja: 'する',
      cefr: 'A1',
    },
  ],
  model: 'm',
  usage: { input_tokens: 1, output_tokens: 1 },
  vocab_id: null,
}

describe('wordEntry', () => {
  it('saves the word as one lookup with its examples and every meaning', () => {
    expect(wordEntry(reservation, 'reservation')).toEqual({
      type: 'word',
      japanese_text: '予約',
      note: null,
      tag_ids: [],
      expressions: [
        {
          english_text: 'reservation',
          formality: 'neutral',
          nuance: 'bookingとほぼ同じ',
          source: 'ai',
          example_sentences: [
            {
              english_sentence: 'I made a reservation for two.',
              japanese_translation: '2名で予約した',
            },
          ],
          vocabulary: [
            {
              surface: 'reservation',
              headword: 'reservation',
              kind: 'word',
              part_of_speech: 'noun',
              meaning_ja: '予約',
              cefr: 'B1',
            },
            {
              surface: 'reservation',
              headword: 'reservation',
              kind: 'word',
              part_of_speech: 'noun',
              meaning_ja: '懸念',
              cefr: 'B1',
            },
            reservation.vocabulary[0],
          ],
        },
      ],
    })
  })

  it("does not let the examples' word list add another meaning for the word itself", () => {
    const word: WordDescription = {
      ...reservation,
      vocabulary: [
        ...reservation.vocabulary,
        {
          ...reservation.vocabulary[0],
          surface: 'Reservation',
          headword: 'Reservation',
          meaning_ja: '予約（例文）',
        },
      ],
    }

    const meanings = wordEntry(word, 'reservation')
      .expressions?.flatMap((e) => e.vocabulary ?? [])
      .filter((v) => v.headword.toLowerCase() === 'reservation')
      .map((v) => v.meaning_ja)

    expect(meanings).toEqual(['予約', '懸念'])
  })

  it('keeps Japanese input as the Japanese text', () => {
    expect(wordEntry(reservation, ' 予約する ').japanese_text).toBe('予約する')
  })
})
