import type { VocabDetail, VocabOverview, VocabSummary } from '../types/vocab'

export const overview: VocabOverview = {
  total: 12,
  kinds: { word: 10, idiom: 2 },
  cefr: { A1: 4, A2: 3, B1: 1, B2: 1, C1: 0, C2: 0, none: 3 },
  tags: [
    { id: 1, name: '日常', color: '#2F6E58', count: 7 },
    { id: 2, name: '旅行', color: '#2F6E58', count: 0 },
  ],
}

export const hungry: VocabSummary = {
  id: 5,
  kind: 'word',
  headword: 'hungry',
  cefr: 'A1',
  meanings: ['おなかがすいた'],
  occurrence_count: 2,
  tags: [{ id: 1, name: '日常', color: '#2F6E58' }],
}

export const hungryDetail: VocabDetail = {
  id: 5,
  kind: 'word',
  headword: 'hungry',
  cefr: 'A1',
  meanings: [{ id: 9, meaning_ja: 'おなかがすいた', part_of_speech: 'adjective' }],
  tags: [{ id: 1, name: '日常', color: '#2F6E58' }],
  occurrences: [
    {
      expression_id: 31,
      english_text: "I'm so hungry.",
      entry_id: 12,
      japanese_text: 'おなかすいた',
      meaning_ja: 'おなかがすいた',
    },
  ],
}
