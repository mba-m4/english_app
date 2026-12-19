import type { LessonSummary, Syllabus } from '../types/curriculum'

export function allLessons(syllabus: Syllabus): LessonSummary[] {
  return syllabus.chapters.flatMap((c) => c.lessons)
}

/** "1 / 3 講義を読んだ". */
export function progressText(syllabus: Syllabus): string {
  const lessons = allLessons(syllabus)
  return `${lessons.filter((l) => l.read).length} / ${lessons.length} 講義を読んだ`
}

/** The first written lesson not read yet; else the first slot still to be written. */
export function nextLesson(syllabus: Syllabus): LessonSummary | undefined {
  const lessons = allLessons(syllabus)
  return lessons.find((l) => l.written && !l.read) ?? lessons.find((l) => !l.written)
}
