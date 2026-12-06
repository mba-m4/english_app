import type { AddedWithin } from './entry'
import type { Cefr, VocabDetail, VocabKind } from './vocab'
/** The one learning state of a word, the same on every screen (it fades without review). */
export type RecallState = 'new' | 'forgotten' | 'learning' | 'remembered'
/**
 * ja_to_en_input: the learner types the English instead of picking a choice.
 * flashcard: the learner flips the card and grades their own recall.
 * cloze: pick the word that fills the blank in a phrase it was looked up in.
 * speaking: say the English; the browser's transcript is graded like typed input.
 */
export type QuizType =
  'ja_to_en' | 'en_to_ja' | 'ja_to_en_input' | 'flashcard' | 'cloze' | 'speaking'
export type SelfGrade = 'again' | 'hard' | 'good' | 'easy'
export type ReviewResult = 'correct' | 'incorrect' | 'skip'

export interface StudyOverview {
  total: number
  due_count: number
  status_counts: Record<RecallState, number>
  reviews_today: number
  daily_goal: number
  time_limit_seconds: number | null
  /** Questions in one session. */
  session_size: number
}

/** The part of the word book being studied, as chosen on the home tiles. */
export interface StudySlice {
  kind?: VocabKind
  /** 'none' is the words whose level is not judged yet. */
  cefr?: Cefr | 'none'
  tagId?: number
  /** Only the words registered today / in the last 7 days. */
  added?: AddedWithin
}

export interface SessionRequest {
  status?: RecallState | 'all'
  limit?: number
  quiz_type?: QuizType
  kind?: VocabKind
  cefr?: Cefr | 'none'
  tag_id?: number
  added?: AddedWithin
}

export interface QuizItem {
  study_item_id: number
  vocab_id: number
  quiz_type: QuizType
  status: RecallState
  prompt: string
  choices: string[]
  /** Only flashcards carry the answer, for the back of the card. */
  answer?: string | null
  /** Cloze items carry the Japanese of the phrase. */
  hint?: string | null
  /** Questions asked in Japanese: a sentence with the answer blanked out, and its Japanese. */
  example?: string | null
  example_translation?: string | null
  /** The word's pronunciation (IPA, without slashes), when known. */
  ipa?: string | null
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
  status: RecallState
  /** The studied word with its meanings and the phrases it came from. */
  vocab: VocabDetail
}

export interface WeakWord {
  study_item_id: number
  vocab_id: number
  headword: string
  meaning_ja: string | null
  miss_count: number
}

export interface StudyStats {
  total_reviews: number
  reviews_today: number
  accuracy: number | null
  streak_days: number
  mastered_ratio: number
  weak_words: WeakWord[]
}

export interface BoardCard {
  vocab_id: number
  kind: VocabKind
  headword: string
  cefr: Cefr | null
  meanings: string[]
  /** Estimated recall (0–1) on the forgetting curve; null if never studied. */
  retention: number | null
  due_date: string | null
  /** Local day it was last answered; null if never. */
  last_studied: string | null
  /** Times it was answered wrong or skipped. */
  misses: number
  /** When it joined the word book (UTC, ISO). */
  added_at: string
}

export interface StudyBoard {
  columns: Record<RecallState, BoardCard[]>
}

export interface StudyCalendar {
  /** 84 local days of review counts, oldest first. */
  days: { date: string; reviews: number }[]
  /** Due reviews for the next 14 days, today first (overdue ones count as today). */
  forecast: { date: string; due: number }[]
}

export type RecallCounts = Record<RecallState, number>

/** Learning states per word book section (each home tile is a "book" or "chapter"). */
export interface StudyProgress {
  all: RecallCounts
  kinds: Record<VocabKind, RecallCounts>
  cefr: Record<Cefr | 'none', RecallCounts>
  /** Keyed by tag id; tags without words are missing. */
  tags: Record<number, RecallCounts>
  /** Words with at least one scene, each counted once. */
  tagged: RecallCounts
  added_today: RecallCounts
}

/** The question as the learner saw it, sent to be explained by the AI. */
export interface ExplainRequest {
  quiz_type: QuizType
  prompt: string
  hint?: string | null
  choices: string[]
  selected_answer: string | null
}

/** The AI's teacher-style explanation of one answered question. */
export interface AnswerExplanationAi {
  /** The one thing to take away. */
  point: string
  /** How the sentence's grammar decides the answer; empty without a sentence. */
  grammar: string
  why_not: { choice: string; reason: string }[]
  word_notes: string
  related: { expression: string; note: string }[]
  /** Saved earlier, so the AI was not asked again. */
  cached: boolean
}
