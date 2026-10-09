import type { EntryCreate, EntryDetail, EntryList } from '../types/entry'
import { buildUrl, request } from './client'

export interface ListEntriesParams {
  query?: string
  page?: number
  pageSize?: number
}

export function listEntries({ query, page, pageSize }: ListEntriesParams = {}): Promise<EntryList> {
  return request(buildUrl('/api/entries', { query, page, page_size: pageSize }))
}

export function createEntry(data: EntryCreate): Promise<EntryDetail> {
  return request(buildUrl('/api/entries'), { method: 'POST', body: JSON.stringify(data) })
}

export function deleteEntry(id: number): Promise<void> {
  return request(buildUrl(`/api/entries/${id}`), { method: 'DELETE' })
}

export function getEntry(id: number): Promise<EntryDetail> {
  return request(buildUrl(`/api/entries/${id}`))
}
