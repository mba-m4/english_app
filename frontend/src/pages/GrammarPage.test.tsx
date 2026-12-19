import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { dueExercises, getSyllabus, moveLesson } from '../api/curriculum'
import { dueExercise, emptySlot, grammar } from '../test/curriculumFixtures'
import { renderWithQuery } from '../test/render'
import { GrammarPage } from './GrammarPage'

vi.mock('../api/curriculum')

beforeEach(() => {
  vi.mocked(getSyllabus).mockResolvedValue(grammar)
  vi.mocked(moveLesson).mockResolvedValue(emptySlot)
  vi.mocked(dueExercises).mockResolvedValue([])
})

afterEach(() => {
  vi.resetAllMocks()
})

describe('GrammarPage', () => {
  it('shows how far the course has gone and the next lesson to read', async () => {
    renderWithQuery(<GrammarPage />)

    expect(await screen.findByText('1 / 3 講義を読んだ')).toBeInTheDocument()
    const next = screen.getByRole('link', { name: /次の講義/ })
    expect(next).toHaveAttribute('href', '/lessons/12')
    expect(next).toHaveTextContent('主語と動詞の一致')
  })

  it('offers the review due today', async () => {
    vi.mocked(dueExercises).mockResolvedValue([dueExercise, { ...dueExercise, id: 2 }])
    renderWithQuery(<GrammarPage />)

    expect(await screen.findByRole('link', { name: /今日の復習 2問/ })).toHaveAttribute(
      'href',
      '/grammar/review',
    )
  })

  it('lists every chapter with its lessons, their state and level', async () => {
    renderWithQuery(<GrammarPage />)

    const first = await screen.findByRole('region', { name: '第1章 文の基本' })
    const [read, written] = within(first).getAllByRole('link')
    expect(read).toHaveAttribute('href', '/lessons/11')
    expect(read).toHaveTextContent('1.')
    expect(read).toHaveTextContent('既読')
    expect(written).toHaveTextContent('★')
    expect(written).toHaveTextContent('B1')
    const second = screen.getByRole('region', { name: '第2章 時制' })
    expect(within(second).getByRole('link')).toHaveTextContent('未作成')
  })

  it('explains the personal chapter while it is empty', async () => {
    renderWithQuery(<GrammarPage />)

    const personal = await screen.findByRole('region', { name: 'あなた専用' })
    expect(personal).toHaveTextContent('弱点')
  })

  it('reorders lessons within a chapter', async () => {
    const user = userEvent.setup()
    renderWithQuery(<GrammarPage />)
    await screen.findByRole('region', { name: '第1章 文の基本' })

    await user.click(screen.getByRole('button', { name: '並べ替え' }))
    const first = screen.getByRole('region', { name: '第1章 文の基本' })
    expect(within(first).getByRole('button', { name: '文型と語順を上へ' })).toBeDisabled()
    await user.click(within(first).getByRole('button', { name: '文型と語順を下へ' }))

    expect(moveLesson).toHaveBeenCalledWith(11, 1)
    await user.click(screen.getByRole('button', { name: '完了' }))
    expect(screen.queryByRole('button', { name: /を下へ/ })).toBeNull()
  })
})
