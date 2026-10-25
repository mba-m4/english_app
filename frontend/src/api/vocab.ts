import type { Cefr, VocabDetail, VocabKind, VocabList, VocabOverview } from '../types/vocab'
import { buildUrl, request } from './client'

export interface ListVocabParams {
  kind?: VocabKind
  /** 'none' lists items whose level is not judged yet. */
  cefr?: Cefr | 'none'
  tagId?: number
  query?: string
  page?: number
  pageSize?: number
}

export function listVocab({
  kind,
  cefr,
  tagId,
  query,
  page,
  pageSize,
}: ListVocabParams = {}): Promise<VocabList> {
  return request(
    buildUrl('/api/vocab', { kind, cefr, tag_id: tagId, query, page, page_size: pageSize }),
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
