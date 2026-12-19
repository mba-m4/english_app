import { screen } from '@testing-library/react'
import { Route, Routes } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { dueExercises, getLesson, lessonExercises } from '../api/curriculum'
import { dueExercise, exercises, lesson } from '../test/curriculumFixtures'
import { renderWithQuery } from '../test/render'
import { GrammarReviewPage, LessonPracticePage } from './ExercisePages'

vi.mock('../api/curriculum')

afterEach(() => {
  vi.resetAllMocks()
})

describe('LessonPracticePage', () => {
  it("runs the lesson's exercises and goes back to the lesson", async () => {
    vi.mocked(getLesson).mockResolvedValue(lesson)
    vi.mocked(lessonExercises).mockResolvedValue(exercises)
    renderWithQuery(
      <Routes>
        <Route path="/lessons/:id/practice" element={<LessonPracticePage />} />
      </Routes>,
      { route: '/lessons/12/practice' },
    )

    expect(await screen.findByRole('heading', { name: '確認問題' })).toBeInTheDocument()
    expect(screen.getByText('第1章 2. 主語と動詞の一致')).toBeInTheDocument()
    expect(screen.getByText('1 / 5')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: '← 講義' })).toHaveAttribute('href', '/lessons/12')
  })
})

describe('GrammarReviewPage', () => {
  it('runs the exercises due today', async () => {
    vi.mocked(dueExercises).mockResolvedValue([dueExercise])
    renderWithQuery(<GrammarReviewPage />)

    expect(await screen.findByRole('heading', { name: '文法の復習' })).toBeInTheDocument()
    expect(screen.getByText('1 / 1')).toBeInTheDocument()
  })

  it('says when nothing is due', async () => {
    vi.mocked(dueExercises).mockResolvedValue([])
    renderWithQuery(<GrammarReviewPage />)

    expect(await screen.findByText(/今日の復習はありません/)).toBeInTheDocument()
  })
})
