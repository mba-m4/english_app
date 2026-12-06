import type { AddedWithin } from '../types/entry'
import type {
  Cefr,
  VocabDetail,
  VocabKind,
  VocabList,
  VocabOverview,
  WordExplanationAi,
} from '../types/vocab'
import { buildUrl, request } from './client'

export interface ListVocabParams {
  kind?: VocabKind
  /** 'none' lists items whose level is not judged yet. */
  cefr?: Cefr | 'none'
  tagId?: number
  query?: string
  added?: AddedWithin
  page?: number
  pageSize?: number
}

export function listVocab({
  kind,
  cefr,
  tagId,
  query,
  added,
  page,
  pageSize,
}: ListVocabParams = {}): Promise<VocabList> {
  return request(
    buildUrl('/api/vocab', { kind, cefr, tag_id: tagId, query, added, page, page_size: pageSize }),
  )
}

export function getVocabOverview(): Promise<VocabOverview> {
  return request(buildUrl('/api/vocab/overview'))
}

export function getVocab(id: number): Promise<VocabDetail> {
  return request(buildUrl(`/api/vocab/${id}`))
}

export interface VocabUpdate {
  cefr?: Cefr | null
  tag_ids?: number[]
}

export function updateVocab(id: number, data: VocabUpdate): Promise<VocabDetail> {
  return request(buildUrl(`/api/vocab/${id}`), { method: 'PATCH', body: JSON.stringify(data) })
}

export function deleteVocab(id: number): Promise<void> {
  return request(buildUrl(`/api/vocab/${id}`), { method: 'DELETE' })
}

/** Ask the AI for the pronunciation of up to 100 words that have none yet. */
export function fillPronunciations(): Promise<{ filled: number; remaining: number }> {
  return request(buildUrl('/api/vocab/pronunciations'), { method: 'POST' })
}

/** Ask the AI for look-alike wrong choices for up to 40 words that have none yet. */
export function fillConfusables(): Promise<{ filled: number; remaining: number }> {
  return request(buildUrl('/api/vocab/confusables'), { method: 'POST' })
}

/** The AI's explanation of a word: made on the first request, then the saved one. */
export function explainVocab(id: number): Promise<WordExplanationAi> {
  return request(buildUrl(`/api/vocab/${id}/explanation`), { method: 'POST' })
}
