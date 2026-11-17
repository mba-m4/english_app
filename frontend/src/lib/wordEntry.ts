import type { WordDescription } from '../types/ai'
import type { EntryCreate } from '../types/entry'
import { containsJapanese } from './text'

/** Save a looked-up word as one lookup: the word with its example phrases. Every meaning
 * is passed as AI info for the word, and the examples' words are registered too. */
export function wordEntry(word: WordDescription, input: string): EntryCreate {
  const text = input.trim()
  return {
    type: 'word',
    japanese_text: containsJapanese(text) ? text : word.japanese_text,
    note: null,
    tag_ids: [],
    expressions: [
      {
        english_text: word.headword,
        formality: 'neutral',
        nuance: word.explanation,
        source: 'ai',
        example_sentences: word.examples,
        vocabulary: [
          ...word.meanings.map((m) => ({
            surface: word.headword,
            headword: word.headword,
            kind: word.kind,
            part_of_speech: m.part_of_speech,
            meaning_ja: m.meaning_ja,
            cefr: word.cefr,
          })),
          // The meanings above describe the word itself; the examples' word list must
          // not add a second, context-only meaning for it.
          ...word.vocabulary.filter(
            (v) => v.kind !== word.kind || v.headword.toLowerCase() !== word.headword.toLowerCase(),
          ),
        ],
      },
    ],
  }
}
