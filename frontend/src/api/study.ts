import type {
  QuizItem,
  ReviewRequest,
  ReviewResponse,
  SessionRequest,
  StudyBoard,
  StudyCalendar,
  StudyOverview,
  StudyProgress,
  StudySlice,
  StudyStats,
} from '../types/study'
import { buildUrl, request } from './client'

export function getStudyOverview({
  kind,
  cefr,
  tagId,
  added,
}: StudySlice = {}): Promise<StudyOverview> {
  return request(buildUrl('/api/study/overview', { kind, cefr, tag_id: tagId, added }))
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

export function getStudyBoard({ kind, cefr, tagId, added }: StudySlice = {}): Promise<StudyBoard> {
  return request(buildUrl('/api/study/board', { kind, cefr, tag_id: tagId, added }))
}

export function getStudyProgress(): Promise<StudyProgress> {
  return request(buildUrl('/api/study/progress'))
}

export function getStudyCalendar(): Promise<StudyCalendar> {
  return request(buildUrl('/api/study/calendar'))
}
