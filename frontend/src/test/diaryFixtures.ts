import type { Diary } from '../types/diary'

export const parkDiary: Diary = {
  id: 4,
  written_on: '2026-12-07',
  original_text: 'Today I go to the park. It was very relax.',
  corrected_text: 'Today I went to the park. It was very relaxing.',
  model_text: 'I spent a relaxing afternoon at the park today.',
  model_translation: '今日は公園でのんびりした午後を過ごした。',
  comment: '過去形と形容詞の形に気をつけよう',
  scores: {
    task_response: { band: 6, comment: '伝えたいことは伝わる' },
    coherence_cohesion: { band: 6, comment: 'つなぎ言葉が少ない' },
    lexical_resource: { band: 5, comment: 'relax/relaxing の混同' },
    grammatical_range_accuracy: { band: 6, comment: '時制の誤り' },
  },
  overall_band: 6,
  corrections: [
    {
      id: 1,
      original: 'go',
      corrected: 'went',
      category: 'grammar',
      explanation: '今日のすでに終わったことなので過去形',
      lesson: { id: 8, label: '第2章 8.', title: '過去形と過去進行形' },
    },
    {
      id: 2,
      original: 'relax',
      corrected: 'relaxing',
      category: 'vocabulary',
      explanation: 'relax は動詞。「くつろげる」は形容詞 relaxing',
    },
  ],
  model_notes: [
    {
      id: 1,
      corrected: 'Today I went to the park.',
      model: 'I spent a relaxing afternoon',
      explanation: '「行った」だけでなく、どう過ごしたかまで伝わる',
    },
    { id: 2, corrected: '', model: 'today', explanation: '文末に置くと流れが自然' },
  ],
  words: [
    {
      vocab_id: 11,
      role: 'used',
      kind: 'word',
      headword: 'park',
      meaning_ja: '公園',
      cefr: 'A1',
      ipa: 'pɑːrk',
    },
    {
      vocab_id: 12,
      role: 'suggested',
      kind: 'word',
      headword: 'relaxing',
      meaning_ja: 'くつろげる',
      cefr: 'B1',
      ipa: null,
    },
  ],
}
