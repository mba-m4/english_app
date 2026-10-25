import type { BoardColumn } from '../types/study'

export const COLUMN_LABELS: Record<BoardColumn, string> = {
  not_yet: '覚えていない',
  learning: '覚えかけ',
  remembered: '覚えた',
}

/** Tailwind color classes per column, from the design tokens. */
export const COLUMN_TEXT: Record<BoardColumn, string> = {
  not_yet: 'text-forgetting',
  learning: 'text-learning',
  remembered: 'text-remembered',
}

export const COLUMN_BG: Record<BoardColumn, string> = {
  not_yet: 'bg-forgetting',
  learning: 'bg-learning',
  remembered: 'bg-remembered',
}
