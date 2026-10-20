import type { EntryType } from '../types/entry'
import type {
  QuizItem,
  ReviewRequest,
  ReviewResponse,
  SessionRequest,
  StudyBoard,
  StudyCalendar,
  StudyOverview,
  StudyStats,
} from '../types/study'
import { buildUrl, request } from './client'

export function getStudyOverview(tagId?: number): Promise<StudyOverview> {
  return request(buildUrl('/api/study/overview', { tag_id: tagId }))
}

export async function startStudySession(data: SessionRequest): Promise<QuizItem[]> {
  const body = await request<{ items: QuizItem[] }>(buildUrl('/api/study/session'), {
    method: 'POST',
    body: JSON.stringify(data),
  })
  return body.items
}

export function reviewStudyItem(studyItemId: number, data: ReviewRequest): Promise<ReviewResponse> {
  return request(buildUrl(`/api/study/${studyItemId}/review`), {
    method: 'POST',
    body: JSON.stringify(data),
  })
}

export function getStudyStats(): Promise<StudyStats> {
  return request(buildUrl('/api/study/stats'))
}

export function getStudyBoard({
  type,
  tagId,
}: { type?: EntryType; tagId?: number } = {}): Promise<StudyBoard> {
  return request(buildUrl('/api/study/board', { type, tag_id: tagId }))
}

export function getStudyCalendar(): Promise<StudyCalendar> {
  return request(buildUrl('/api/study/calendar'))
}
