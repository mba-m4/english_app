import type { Feedback } from '../components/writing/WritingFeedback'
import type { DiaryWord } from './diary'

export type IeltsPart =
  | 'writing_task1'
  | 'writing_task2'
  | 'reading_section1'
  | 'reading_section2'
  | 'reading_section3'
  | 'listening_part1'
  | 'listening_part2'
  | 'listening_part3'
  | 'listening_part4'
  | 'speaking_part1'
  | 'speaking_part2'
  | 'speaking_part3'

export type WritingPart = 'writing_task1' | 'writing_task2'

export interface LessonSummary {
  id: number
  part: IeltsPart
  title: string
  updated_at: string
}

export interface Lesson extends LessonSummary {
  /** Markdown. */
  body: string
}

export interface WritingPrompt {
  id: number
  part: WritingPart
  /** Task 2: opinion, discussion, advantages, problem_solution, two_part. */
  essay_type: string
  prompt: string
  created_at: string
  essay_count: number
}

export interface EssaySummary {
  id: number
  part: WritingPart
  prompt: string
  word_count: number
  submitted_at: string
  /** null until Claude grades it. */
  overall_band: number | null
}

export interface Essay {
  id: number
  part: WritingPart
  prompt_id: number | null
  prompt: string
  text: string
  word_count: number
  seconds_spent: number | null
  submitted_at: string
  graded_at: string | null
  feedback: Feedback | null
  words: DiaryWord[]
}
