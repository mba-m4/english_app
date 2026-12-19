import type { Essay, EssaySummary, WritingPrompt } from '../types/ielts'
import { parkDiary } from './diaryFixtures'

export const prompt: WritingPrompt = {
  id: 7,
  part: 'writing_task2',
  essay_type: 'opinion',
  prompt:
    'Some people think children should start school very young. To what extent do you agree or disagree?',
  created_at: '2026-12-19T10:00:00',
  essay_count: 1,
}

export const waitingEssay: EssaySummary = {
  id: 12,
  part: 'writing_task2',
  prompt: prompt.prompt,
  word_count: 262,
  submitted_at: '2026-12-19T10:00:00',
  overall_band: null,
}

export const gradedEssay: EssaySummary = { ...waitingEssay, id: 11, overall_band: 6.5 }

export const essay: Essay = {
  id: 12,
  part: 'writing_task2',
  prompt_id: 7,
  prompt: prompt.prompt,
  text: parkDiary.original_text,
  word_count: 262,
  seconds_spent: 2280,
  submitted_at: '2026-12-19T10:00:00',
  graded_at: null,
  feedback: null,
  words: [],
}

export const graded: Essay = {
  ...essay,
  graded_at: '2026-12-19T11:00:00',
  feedback: {
    corrected_text: parkDiary.corrected_text,
    model_text: parkDiary.model_text,
    model_translation: parkDiary.model_translation,
    comment: parkDiary.comment,
    scores: parkDiary.scores,
    overall_band: 6,
    corrections: parkDiary.corrections,
    model_notes: parkDiary.model_notes,
  },
  words: parkDiary.words,
}
