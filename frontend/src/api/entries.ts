import type {
  EntryCreate,
  EntryDetail,
  EntryList,
  EntryUpdate,
  ExpressionCreate,
  SimilarEntry,
} from '../types/entry'
import { buildUrl, request } from './client'

export interface ListEntriesParams {
  query?: string
  page?: number
  pageSize?: number
  tagId?: number
}

export function listEntries({
  query,
  page,
  pageSize,
  tagId,
}: ListEntriesParams = {}): Promise<EntryList> {
  return request(buildUrl('/api/entries', { query, page, page_size: pageSize, tag_id: tagId }))
}

export function createEntry(data: EntryCreate): Promise<EntryDetail> {
  return request(buildUrl('/api/entries'), { method: 'POST', body: JSON.stringify(data) })
}

export function updateEntry(id: number, data: EntryUpdate): Promise<EntryDetail> {
  return request(buildUrl(`/api/entries/${id}`), { method: 'PATCH', body: JSON.stringify(data) })
}

export function deleteEntry(id: number): Promise<void> {
  return request(buildUrl(`/api/entries/${id}`), { method: 'DELETE' })
}

export function getEntry(id: number): Promise<EntryDetail> {
  return request(buildUrl(`/api/entries/${id}`))
}

export async function findDuplicates(japaneseText: string): Promise<SimilarEntry[]> {
  const body = await request<{ duplicate_candidates: SimilarEntry[] }>(
    buildUrl('/api/entries/duplicates'),
    { method: 'POST', body: JSON.stringify({ japanese_text: japaneseText }) },
  )
  return body.duplicate_candidates
}

export function addExpressions(
  entryId: number,
  expressions: ExpressionCreate[],
): Promise<EntryDetail> {
  return request(buildUrl(`/api/entries/${entryId}/expressions`), {
    method: 'POST',
    body: JSON.stringify({ expressions }),
  })
}
