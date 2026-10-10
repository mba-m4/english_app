import type { Tag } from '../types/entry'
import { buildUrl, request } from './client'

export function listTags(): Promise<Tag[]> {
  return request(buildUrl('/api/tags'))
}

export function createTag(name: string): Promise<Tag> {
  return request(buildUrl('/api/tags'), { method: 'POST', body: JSON.stringify({ name }) })
}
