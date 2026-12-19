import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { getLesson, markRead } from '../api/curriculum'
import { emptySlot, lesson } from '../test/curriculumFixtures'
import { renderWithQuery } from '../test/render'
import { LessonPage } from './LessonPage'

vi.mock('../api/curriculum')

function setup(route = '/lessons/12') {
  renderWithQuery(
    <Routes>
      <Route path="/lessons/:id" element={<LessonPage />} />
    </Routes>,
    { route },
  )
  return userEvent.setup()
}

afterEach(() => {
  vi.resetAllMocks()
})

describe('LessonPage', () => {
  it('renders the lesson Markdown under its place in the course', async () => {
    vi.mocked(getLesson).mockResolvedValue(lesson)
    setup()

    expect(await screen.findByRole('heading', { name: '主語と動詞の一致' })).toBeInTheDocument()
    expect(screen.getByText(/第1章 2\./)).toHaveTextContent('第1章 2.・CEFR B1')
    expect(screen.getByRole('heading', { name: 'ひとことで' })).toBeInTheDocument()
    expect(screen.getByText('複数')).toContainHTML('strong')
    expect(screen.getByRole('table')).toHaveTextContent('everyone')
    expect(screen.getByRole('link', { name: '← 英文法' })).toHaveAttribute('href', '/grammar')
  })

  it('keeps the questions asked while reading under the lesson', async () => {
    vi.mocked(getLesson).mockResolvedValue(lesson)
    setup()

    const notes = await screen.findByRole('region', { name: '補足・Q&A' })
    expect(
      within(notes).getByRole('heading', { name: 'Q. the number of は？' }),
    ).toBeInTheDocument()
    expect(notes).toHaveTextContent('単数扱い')
  })

  it('marks the lesson read and goes on to the next', async () => {
    vi.mocked(getLesson).mockResolvedValue(lesson)
    vi.mocked(markRead).mockResolvedValue({ ...lesson, read: true })
    const user = setup()

    await user.click(await screen.findByRole('button', { name: '読んだ' }))

    expect(markRead).toHaveBeenCalledWith(12, true)
    expect(await screen.findByRole('button', { name: '既読' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /次の講義/ })).toHaveAttribute('href', '/lessons/13')
    expect(screen.getByRole('link', { name: /前の講義/ })).toHaveAttribute('href', '/lessons/11')
  })

  it("leads on to the lesson's exercises", async () => {
    vi.mocked(getLesson).mockResolvedValue(lesson)
    setup()

    expect(await screen.findByRole('link', { name: '確認問題を解く（5問）' })).toHaveAttribute(
      'href',
      '/lessons/12/practice',
    )
  })

  it('says how to get exercises when there are none', async () => {
    vi.mocked(getLesson).mockResolvedValue({ ...lesson, exercise_count: 0 })
    setup()

    expect(await screen.findByText(/講義の確認問題を作って/)).toBeInTheDocument()
  })

  it('says how to have an empty slot written', async () => {
    vi.mocked(getLesson).mockResolvedValue(emptySlot)
    setup('/lessons/13')

    expect(await screen.findByText(/まだ本文がありません/)).toBeInTheDocument()
    expect(screen.getByText(/英文法の講義を作って/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: '読んだ' })).toBeNull()
  })

  it('goes back to the IELTS part for an IELTS lesson', async () => {
    vi.mocked(getLesson).mockResolvedValue({
      ...lesson,
      course: 'ielts',
      chapter_key: 'writing_task2',
      chapter_title: 'Writing Task 2',
    })
    setup()

    expect(await screen.findByRole('link', { name: '← Writing Task 2' })).toHaveAttribute(
      'href',
      '/ielts/writing_task2',
    )
  })
})
