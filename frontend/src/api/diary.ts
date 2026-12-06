import type { Diary, DiarySummary } from '../types/diary'
import { buildUrl, request } from './client'

export function listDiaries(): Promise<DiarySummary[]> {
  return request(buildUrl('/api/diaries'))
}

export function getDiary(id: number): Promise<Diary> {
  return request(buildUrl(`/api/diaries/${id}`))
}

export function deleteDiary(id: number): Promise<void> {
  return request(buildUrl(`/api/diaries/${id}`), { method: 'DELETE' })
}
