export type Course = 'grammar' | 'ielts'

/** Enough to link to a lesson: 第1章 3. 主語と動詞の一致. */
export interface LessonRef {
  id: number
  label: string
  title: string
}

export interface LessonSummary {
  id: number
  /** Its number in the course: "3." (grammar numbers run through the chapters). */
  label: string
  title: string
  cefr: string | null
  /** Matters most for IELTS from around B1. */
  focus: boolean
  /** Claude has written its body. */
  written: boolean
  read: boolean
}

export interface Chapter {
  id: number
  /** The IELTS part, or "personal"; null for ordinary chapters. */
  key: string | null
  /** "第1章", or the title itself where chapters are not numbered. */
  label: string
  title: string
  personal: boolean
  lessons: LessonSummary[]
}

export interface Syllabus {
  course: Course
  chapters: Chapter[]
}

export interface Lesson {
  id: number
  course: Course
  chapter_id: number
  /** The IELTS part, or "personal"; null for ordinary chapters. */
  chapter_key: string | null
  chapter_title: string
  /** Where it sits: "第2章 7.", "あなた専用 1.", "Writing Task 2 1.". */
  label: string
  title: string
  cefr: string | null
  goal: string
  focus: boolean
  /** Markdown; null until Claude writes it. */
  body: string | null
  /** Questions asked while reading and their answers (Markdown). */
  notes: string
  read: boolean
  updated_at: string
  exercise_count: number
  prev_id: number | null
  next_id: number | null
}

export type ExerciseKind = 'choice' | 'fill' | 'correct' | 'reorder' | 'transform'

/** A check question as the learner sees it: no answers until answered. */
export interface Exercise {
  id: number
  lesson_id: number
  kind: ExerciseKind
  /** A sentence with ___, the sentence to fix, the Japanese to build, or what to rewrite. */
  prompt: string
  /** choice: the options; reorder: the pieces (in order; shuffled when shown). */
  choices: string[]
  /** e.g. "12/18 の日記より" when made from one of the learner's own mistakes. */
  origin: string
  due_on: string | null
}

export interface DueExercise extends Exercise {
  lesson: LessonRef
}

export interface AttemptResult {
  correct: boolean
  answers: string[]
  explanation: string
  due_on: string
}
