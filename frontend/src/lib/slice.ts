import type { StudySlice } from '../types/study'
import { CEFR_LEVELS, type Cefr } from '../types/vocab'

/** Read the word book slice (kind / level / scene) chosen on the home tiles from a URL. */
export function parseSlice(params: URLSearchParams): StudySlice {
  const kind = params.get('kind')
  const cefr = params.get('cefr')
  return {
    kind: kind === 'word' || kind === 'idiom' ? kind : undefined,
    cefr:
      cefr === 'none' || CEFR_LEVELS.includes(cefr as Cefr) ? (cefr as Cefr | 'none') : undefined,
    tagId: Number(params.get('tag_id')) || undefined,
  }
}

/** The slice as a query string, e.g. "cefr=B1&tag_id=2" (empty for the whole book). */
export function sliceQuery({ kind, cefr, tagId }: StudySlice): string {
  const params = new URLSearchParams()
  if (kind) params.set('kind', kind)
  if (cefr) params.set('cefr', cefr)
  if (tagId !== undefined) params.set('tag_id', String(tagId))
  return params.toString()
}

export function isWholeBook(slice: StudySlice): boolean {
  return !slice.kind && !slice.cefr && slice.tagId === undefined
}

export function sliceTitle(slice: StudySlice, tagName?: string): string {
  if (slice.tagId !== undefined) return tagName ?? 'シーン'
  if (slice.cefr === 'none') return 'レベル未判定'
  if (slice.cefr) return `CEFR ${slice.cefr}`
  if (slice.kind === 'idiom') return '熟語・句動詞'
  return 'すべての単語'
}
