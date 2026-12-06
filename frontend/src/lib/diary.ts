import type { CorrectionCategory, IeltsCriterion } from '../types/diary'

export const CRITERIA: { key: IeltsCriterion; short: string; name: string; ja: string }[] = [
  { key: 'task_response', short: 'TR', name: 'Task Response', ja: '内容' },
  { key: 'coherence_cohesion', short: 'CC', name: 'Coherence & Cohesion', ja: '構成' },
  { key: 'lexical_resource', short: 'LR', name: 'Lexical Resource', ja: '語彙' },
  {
    key: 'grammatical_range_accuracy',
    short: 'GRA',
    name: 'Grammatical Range & Accuracy',
    ja: '文法',
  },
]

export const CATEGORY_LABELS: Record<CorrectionCategory, string> = {
  grammar: '文法',
  vocabulary: '語彙・語法',
  naturalness: '自然さ',
  spelling: '綴り',
  punctuation: '句読点',
}

export interface Segment {
  text: string
  marked: boolean
}

const escape = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

function find(text: string, phrase: string, from: number): number {
  // Whole words: "go" is not marked inside "Going".
  const pattern = new RegExp(`(?<![\\w'])${escape(phrase)}(?![\\w'])`, 'gi')
  pattern.lastIndex = from
  return pattern.exec(text)?.index ?? -1
}

/**
 * The text cut into pieces with the corrected parts marked. Corrections come in the
 * diary's order, so each is looked for after the previous one first.
 */
export function markPhrases(text: string, phrases: string[]): Segment[] {
  const spans: [number, number][] = []
  let cursor = 0
  for (const phrase of phrases.map((p) => p.trim()).filter(Boolean)) {
    const overlaps = (at: number) => spans.some(([s, e]) => at < e && at + phrase.length > s)
    let at = find(text, phrase, cursor)
    if (at < 0 || overlaps(at)) at = find(text, phrase, 0)
    while (at >= 0 && overlaps(at)) at = find(text, phrase, at + 1)
    if (at < 0) continue
    spans.push([at, at + phrase.length])
    cursor = at + phrase.length
  }
  spans.sort((a, b) => a[0] - b[0])
  const segments: Segment[] = []
  let last = 0
  for (const [start, end] of spans) {
    if (start > last) segments.push({ text: text.slice(last, start), marked: false })
    segments.push({ text: text.slice(start, end), marked: true })
    last = end
  }
  if (last < text.length) segments.push({ text: text.slice(last), marked: false })
  return segments
}

const DIARY_DATE = new Intl.DateTimeFormat('ja-JP', {
  timeZone: 'UTC',
  year: 'numeric',
  month: 'long',
  day: 'numeric',
  weekday: 'short',
})

/** "2026年12月7日(日)" for the diary's day ("2026-12-07"). */
export function formatDiaryDate(day: string): string {
  return DIARY_DATE.format(new Date(`${day}T00:00:00Z`))
}

/** "2026/12/7" for the diary's day. */
export function formatDiaryDay(day: string): string {
  const [y, m, d] = day.split('-').map(Number)
  return `${y}/${m}/${d}`
}

/** A band as IELTS writes it: 6.0, 6.5. */
export function formatBand(band: number): string {
  return band.toFixed(1)
}
