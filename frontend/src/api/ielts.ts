import type {
  Essay,
  EssaySummary,
  IeltsPart,
  Lesson,
  LessonSummary,
  WritingPart,
  WritingPrompt,
} from '../types/ielts'
import { buildUrl, request } from './client'

export function listLessons(part: IeltsPart): Promise<LessonSummary[]> {
  return request(buildUrl('/api/ielts/lessons', { part }))
}

export function getLesson(id: number): Promise<Lesson> {
  return request(buildUrl(`/api/ielts/lessons/${id}`))
}

export function listPrompts(part: WritingPart): Promise<WritingPrompt[]> {
  return request(buildUrl('/api/ielts/prompts', { part }))
}

export function listEssays(): Promise<EssaySummary[]> {
  return request(buildUrl('/api/ielts/essays'))
}

export function getEssay(id: number): Promise<Essay> {
  return request(buildUrl(`/api/ielts/essays/${id}`))
}

export function submitEssay(data: {
  prompt_id: number
  text: string
  seconds_spent: number
}): Promise<Essay> {
  return request(buildUrl('/api/ielts/essays'), {
    method: 'POST',
    body: JSON.stringify(data),
  })
}

export function deleteEssay(id: number): Promise<void> {
  return request(buildUrl(`/api/ielts/essays/${id}`), { method: 'DELETE' })
}
