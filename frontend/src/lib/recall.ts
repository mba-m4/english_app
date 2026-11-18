import type { RecallCounts, RecallState } from '../types/study'

/** Display order: from untouched to remembered, like reading through a book. */
export const RECALL_STATES: RecallState[] = ['new', 'forgotten', 'learning', 'remembered']

export const RECALL_LABELS: Record<RecallState, string> = {
  new: '未学習',
  forgotten: '覚えていない',
  learning: '覚えかけ',
  remembered: '覚えた',
}

/** Tailwind fill classes per state, from the design tokens. */
export const RECALL_BG: Record<RecallState, string> = {
  new: 'bg-unstudied',
  forgotten: 'bg-forgetting',
  learning: 'bg-learning',
  remembered: 'bg-remembered',
}

/** Empty counts, for a section that has no words yet. */
export const NO_WORDS: RecallCounts = { new: 0, forgotten: 0, learning: 0, remembered: 0 }
