import type { Tag, TagUpdate, TagWithCount } from '../types/entry'
import { buildUrl, request } from './client'

export function listTags(): Promise<TagWithCount[]> {
  return request(buildUrl('/api/tags'))
}

export function createTag(name: string): Promise<Tag> {
  return request(buildUrl('/api/tags'), { method: 'POST', body: JSON.stringify({ name }) })
}

export function updateTag(id: number, data: TagUpdate): Promise<Tag> {
  return request(buildUrl(`/api/tags/${id}`), { method: 'PATCH', body: JSON.stringify(data) })
}

export function deleteTag(id: number): Promise<void> {
  return request(buildUrl(`/api/tags/${id}`), { method: 'DELETE' })
}

export function addTagToEntries(id: number, entryIds: number[]): Promise<TagWithCount> {
  return request(buildUrl(`/api/tags/${id}/entries`), {
    method: 'POST',
    body: JSON.stringify({ entry_ids: entryIds }),
  })
}

export function removeTagFromEntries(id: number, entryIds: number[]): Promise<TagWithCount> {
  return request(buildUrl(`/api/tags/${id}/entries/remove`), {
    method: 'POST',
    body: JSON.stringify({ entry_ids: entryIds }),
  })
}
