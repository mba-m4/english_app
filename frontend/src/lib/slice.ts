import type { StudySlice } from '../types/study'
import { CEFR_LEVELS, type Cefr } from '../types/vocab'

/** Read the word book slice (kind / level / scene / period) chosen on the home tiles. */
export function parseSlice(params: URLSearchParams): StudySlice {
  const kind = params.get('kind')
  const cefr = params.get('cefr')
  const added = params.get('added')
  return {
    kind: kind === 'word' || kind === 'idiom' ? kind : undefined,
    cefr:
      cefr === 'none' || CEFR_LEVELS.includes(cefr as Cefr) ? (cefr as Cefr | 'none') : undefined,
    tagId: Number(params.get('tag_id')) || undefined,
    ...(added === 'today' || added === 'week' ? { added } : {}),
  }
}

/** The slice as a query string, e.g. "cefr=B1&tag_id=2" (empty for the whole book). */
export function sliceQuery({ kind, cefr, tagId, added }: StudySlice): string {
  const params = new URLSearchParams()
  if (kind) params.set('kind', kind)
  if (cefr) params.set('cefr', cefr)
  if (tagId !== undefined) params.set('tag_id', String(tagId))
  if (added) params.set('added', added)
  return params.toString()
}

export function isWholeBook(slice: StudySlice): boolean {
  return !slice.kind && !slice.cefr && slice.tagId === undefined && !slice.added
}

export const ADDED_LABELS = { today: '今日', week: '7日以内' } as const

export function sliceTitle(slice: StudySlice, tagName?: string): string {
  if (slice.added === 'today') return '今日登録した単語'
  if (slice.added === 'week') return '7日以内に登録した単語'
  if (slice.tagId !== undefined) return tagName ?? 'シーン'
  if (slice.cefr === 'none') return 'レベル未判定'
  if (slice.cefr) return `CEFR ${slice.cefr}`
  if (slice.kind === 'idiom') return '熟語・句動詞'
  if (slice.kind === 'word') return '単語（熟語を除く）'
  return 'すべての単語・熟語'
}
