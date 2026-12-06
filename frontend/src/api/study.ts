import type {
  AnswerExplanationAi,
  BoardCard,
  ExplainRequest,
  QuizItem,
  RecallState,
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

/** The AI's explanation of an answered question (saved, so asking again is free). */
export function explainStudyItem(
  studyItemId: number,
  data: ExplainRequest,
): Promise<AnswerExplanationAi> {
  return request(buildUrl(`/api/study/${studyItemId}/explanation`), {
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

/** Reschedule a word so it stays in the board column it was dropped on. */
export function moveBoardCard(vocabId: number, state: RecallState): Promise<BoardCard> {
  return request(buildUrl(`/api/study/board/${vocabId}`), {
    method: 'PUT',
    body: JSON.stringify({ state }),
  })
}

export function getStudyProgress(): Promise<StudyProgress> {
  return request(buildUrl('/api/study/progress'))
}

export function getStudyCalendar(): Promise<StudyCalendar> {
  return request(buildUrl('/api/study/calendar'))
}
