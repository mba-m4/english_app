import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { getStudyBoard } from '../api/study'
import { listTags } from '../api/tags'
import { renderWithQuery } from '../test/render'
import type { BoardCard, StudyBoard } from '../types/study'
import { BoardPage } from './BoardPage'

vi.mock('../api/study')
vi.mock('../api/tags')

const card = (overrides: Partial<BoardCard>): BoardCard => ({
  entry_id: 1,
  type: 'phrase',
  japanese_text: '疲れた',
  english_text: "I'm tired.",
  expression_count: 1,
  retention: null,
  due_date: null,
  ...overrides,
})

const board: StudyBoard = {
  columns: {
    not_yet: [
      card({
        entry_id: 1,
        japanese_text: 'おすすめ',
        english_text: 'recommendation',
        type: 'word',
      }),
      card({ entry_id: 2, japanese_text: '二日酔い', english_text: 'hangover', retention: 0.68 }),
    ],
    learning: [
      card({ entry_id: 3, japanese_text: '疲れた', retention: 0.931, due_date: '2026-10-21' }),
    ],
    remembered: [
      card({
        entry_id: 4,
        japanese_text: 'それな',
        english_text: 'Exactly.',
        expression_count: 2,
        retention: 0.964,
        due_date: '2026-11-09',
      }),
    ],
  },
}

beforeEach(() => {
  vi.mocked(getStudyBoard).mockResolvedValue(board)
  vi.mocked(listTags).mockResolvedValue([{ id: 5, name: '仕事', color: '#2F6E58', entry_count: 3 }])
})

afterEach(() => {
  vi.resetAllMocks()
})

describe('BoardPage', () => {
  it('shows three columns from not yet to remembered with counts', async () => {
    renderWithQuery(<BoardPage />)

    const notYet = await screen.findByRole('region', { name: '覚えていない' })
    expect(within(notYet).getByText('2件')).toBeInTheDocument()
    expect(within(notYet).getByText('おすすめ')).toBeInTheDocument()
    expect(within(notYet).getByText('二日酔い')).toBeInTheDocument()
    const learning = screen.getByRole('region', { name: '覚えかけ' })
    expect(within(learning).getByText('疲れた')).toBeInTheDocument()
    const remembered = screen.getByRole('region', { name: '覚えた' })
    expect(within(remembered).getByText('それな')).toBeInTheDocument()

    const regions = screen.getAllByRole('region').map((r) => r.getAttribute('aria-label'))
    expect(regions).toEqual(['覚えていない', '覚えかけ', '覚えた'])
  })

  it('shows the meaning, the recall estimate and the next review on each card', async () => {
    renderWithQuery(<BoardPage />)

    const remembered = await screen.findByRole('region', { name: '覚えた' })
    expect(within(remembered).getByText('Exactly.')).toBeInTheDocument()
    expect(within(remembered).getByText('ほか1件')).toBeInTheDocument()
    expect(within(remembered).getByRole('meter', { name: '記憶 96%' })).toBeInTheDocument()
    expect(within(remembered).getByText('次の復習 11/9')).toBeInTheDocument()

    const notYet = screen.getByRole('region', { name: '覚えていない' })
    expect(within(notYet).getByText('未学習')).toBeInTheDocument()
    expect(within(notYet).getByRole('meter', { name: '記憶 68%' })).toBeInTheDocument()
  })

  it('links each card to its entry', async () => {
    renderWithQuery(<BoardPage />)

    expect(await screen.findByRole('link', { name: /それな/ })).toHaveAttribute(
      'href',
      '/entries/4',
    )
  })

  it('filters by kind and tag', async () => {
    const user = userEvent.setup()
    renderWithQuery(<BoardPage />)
    await screen.findByText('それな')

    await user.selectOptions(screen.getByLabelText('種類'), '単語')
    await user.selectOptions(await screen.findByLabelText('タグ'), '仕事')

    await waitFor(() => expect(getStudyBoard).toHaveBeenLastCalledWith({ type: 'word', tagId: 5 }))
  })

  it('explains how cards move', async () => {
    renderWithQuery(<BoardPage />)

    expect(await screen.findByText(/復習しないまま時間が経つと左へ戻ります/)).toBeInTheDocument()
  })
})
