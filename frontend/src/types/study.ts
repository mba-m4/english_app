import type { EntryType, Expression } from './entry'
export type MasteryStatus = 'new' | 'weak' | 'learning' | 'almost' | 'mastered'
/**
 * ja_to_en_input: the learner types the English instead of picking a choice.
 * flashcard: the learner flips the card and grades their own recall.
 * cloze: pick the expression that fills the blank in its example sentence.
 * speaking: say the English; the browser's transcript is graded like typed input.
 */
export type QuizType =
  'ja_to_en' | 'en_to_ja' | 'ja_to_en_input' | 'flashcard' | 'cloze' | 'speaking'
export type SelfGrade = 'again' | 'hard' | 'good' | 'easy'
export type ReviewResult = 'correct' | 'incorrect' | 'skip'

export interface StudyOverview {
  total: number
  due_count: number
  status_counts: Record<MasteryStatus, number>
  reviews_today: number
  daily_goal: number
  time_limit_seconds: number | null
}

export interface SessionRequest {
  status?: MasteryStatus | 'all'
  limit?: number
  quiz_type?: QuizType
  tag_id?: number
}

export interface QuizItem {
  study_item_id: number
  expression_id: number
  entry_id: number
  quiz_type: QuizType
  status: MasteryStatus
  prompt: string
  choices: string[]
  /** Only flashcards carry the answer, for the back of the card. */
  answer?: string | null
  /** Cloze items carry the example's Japanese translation. */
  hint?: string | null
}

export interface ReviewRequest {
  quiz_type: QuizType
  selected_answer?: string | null
  self_grade?: SelfGrade
  response_time_ms?: number
}

export interface ReviewResponse {
  study_item_id: number
  result: ReviewResult
  correct_answer: string
  interval_days: number
  due_date: string
  status: MasteryStatus
  /** The studied expression with its nuance and examples, for the answer explanation. */
  entry_id: number
  japanese_text: string
  expression: Expression
}

export interface WeakExpression {
  study_item_id: number
  entry_id: number
  english_text: string
  japanese_text: string
  miss_count: number
}

export interface StudyStats {
  total_reviews: number
  reviews_today: number
  accuracy: number | null
  streak_days: number
  mastered_ratio: number
  weak_expressions: WeakExpression[]
}

export type BoardColumn = 'not_yet' | 'learning' | 'remembered'

export interface BoardCard {
  entry_id: number
  type: EntryType
  japanese_text: string
  /** The entry's best-remembered expression, which decides its column. */
  english_text: string
  expression_count: number
  /** Estimated recall (0–1) on the forgetting curve; null if never studied. */
  retention: number | null
  due_date: string | null
}

export interface StudyBoard {
  columns: Record<BoardColumn, BoardCard[]>
}

export interface StudyCalendar {
  /** 84 local days of review counts, oldest first. */
  days: { date: string; reviews: number }[]
  /** Due reviews for the next 14 days, today first (overdue ones count as today). */
  forecast: { date: string; due: number }[]
}
