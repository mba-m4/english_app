import type { Course, Lesson, Syllabus } from '../types/curriculum'
import { buildUrl, request } from './client'

export function getSyllabus(course: Course): Promise<Syllabus> {
  return request(buildUrl(`/api/curriculum/courses/${course}`))
}

export function getLesson(id: number): Promise<Lesson> {
  return request(buildUrl(`/api/curriculum/lessons/${id}`))
}

export function markRead(id: number, read: boolean): Promise<Lesson> {
  return request(buildUrl(`/api/curriculum/lessons/${id}/read`), {
    method: 'PUT',
    body: JSON.stringify({ read }),
  })
}

/** Move a lesson to a place (0 = top) in its chapter. */
export function moveLesson(id: number, position: number): Promise<Lesson> {
  return request(buildUrl(`/api/curriculum/lessons/${id}/move`), {
    method: 'POST',
    body: JSON.stringify({ position }),
  })
}
