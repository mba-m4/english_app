import type { Cefr, VocabKind } from './vocab'

export type IeltsCriterion =
  'task_response' | 'coherence_cohesion' | 'lexical_resource' | 'grammatical_range_accuracy'

export type CorrectionCategory =
  'grammar' | 'vocabulary' | 'naturalness' | 'spelling' | 'punctuation'

export interface CriterionScore {
  band: number
  comment: string
}

export interface DiaryCorrection {
  id: number
  original: string
  corrected: string
  category: CorrectionCategory
  explanation: string
}

export interface DiaryWord {
  vocab_id: number
  /** used: written in the diary; suggested: from the correction or the model text. */
  role: 'used' | 'suggested'
  kind: VocabKind
  headword: string
  meaning_ja: string
  cefr: Cefr | null
  ipa: string | null
}

export interface Diary {
  id: number
  written_on: string
  original_text: string
  corrected_text: string
  /** How the AI would write the same diary. */
  model_text: string
  model_translation: string
  comment: string
  scores: Record<IeltsCriterion, CriterionScore>
  /** IELTS overall: the mean of the four bands to the nearest half band. */
  overall_band: number
  corrections: DiaryCorrection[]
  words: DiaryWord[]
}

export interface DiarySummary {
  id: number
  written_on: string
  excerpt: string
  overall_band: number
  word_count: number
  correction_count: number
}
