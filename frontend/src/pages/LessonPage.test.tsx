import { screen } from '@testing-library/react'
import { Route, Routes } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { getLesson } from '../api/ielts'
import { lesson } from '../test/ieltsFixtures'
import { renderWithQuery } from '../test/render'
import { LessonPage } from './LessonPage'

vi.mock('../api/ielts')

afterEach(() => {
  vi.resetAllMocks()
})

describe('LessonPage', () => {
  it('renders the lesson Markdown, tables included, under its part', async () => {
    vi.mocked(getLesson).mockResolvedValue(lesson)
    renderWithQuery(
      <Routes>
        <Route path="/ielts/lessons/:id" element={<LessonPage />} />
      </Routes>,
      { route: '/ielts/lessons/3' },
    )

    expect(await screen.findByRole('heading', { name: 'Task 2 の全体像' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: '何を問われるか' })).toBeInTheDocument()
    expect(screen.getByText('250語')).toContainHTML('strong')
    expect(screen.getByRole('table')).toHaveTextContent('序論')
    expect(screen.getByRole('link', { name: /Writing Task 2/ })).toHaveAttribute(
      'href',
      '/ielts/writing_task2',
    )
  })
})
